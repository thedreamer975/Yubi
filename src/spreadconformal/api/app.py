"""Hardened FastAPI service exposing `GET /healthz` and `POST /value`."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, MutableMapping
from datetime import date
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from spreadconformal import __version__
from spreadconformal.config import Settings
from spreadconformal.data.schema import MAX_DATE, MIN_DATE, sanitize_text_cell
from spreadconformal.engine.types import Valuation
from spreadconformal.engine.valuation import ValuationEngine
from spreadconformal.errors import SpreadConformalError

logger = logging.getLogger("spreadconformal.api")

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


class _BodyTooLargeError(Exception):
    """Internal control-flow signal when streaming request body exceeds cap."""


class _TokenBucketLimiter:
    """Thread-safe per-client-IP token bucket rate limiter."""

    def __init__(self, rate_per_min: int) -> None:
        self._capacity = float(max(rate_per_min, 1))
        self._refill_per_sec = self._capacity / 60.0
        self._buckets: dict[str, tuple[float, float]] = defaultdict(
            lambda: (self._capacity, time.monotonic())
        )
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets[client_key]
            elapsed = max(0.0, now - last)
            tokens = min(self._capacity, tokens + elapsed * self._refill_per_sec)
            if tokens < 1.0:
                self._buckets[client_key] = (tokens, now)
                return False
            self._buckets[client_key] = (tokens - 1.0, now)
            return True


class _SecurityGuardMiddleware:
    """Pure ASGI middleware enforcing body size caps, rate limits, and request IDs."""

    def __init__(self, app: ASGIApp, *, max_body_bytes: int, limiter: _TokenBucketLimiter) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes
        self._limiter = limiter

    async def _send_json(self, send: Send, status_code: int, detail: str, req_id: str) -> None:
        payload = json.dumps({"detail": detail, "request_id": req_id}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                    (b"x-request-id", req_id.encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self._app(scope, receive, send)
            return

        req_id = uuid.uuid4().hex[:12]
        state = scope.setdefault("state", {})
        if isinstance(state, dict):
            state["request_id"] = req_id

        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        raw_cl = headers.get(b"content-length")
        if raw_cl is not None:
            try:
                if int(raw_cl.decode("ascii")) > self._max_body_bytes:
                    await self._send_json(
                        send,
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        "Request body exceeds maximum allowed size.",
                        req_id,
                    )
                    return
            except ValueError:
                await self._send_json(
                    send, status.HTTP_400_BAD_REQUEST, "Invalid Content-Length header.", req_id
                )
                return

        client = scope.get("client")
        client_ip = str(client[0]) if isinstance(client, tuple | list) and client else "unknown"
        if not self._limiter.allow(client_ip):
            await self._send_json(
                send, status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded.", req_id
            )
            return

        bytes_seen = 0
        response_started = False
        status_code = 500

        async def guarded_receive() -> MutableMapping[str, Any]:
            nonlocal bytes_seen
            message = await receive()
            if message.get("type") == "http.request":
                chunk = message.get("body", b"")
                if isinstance(chunk, bytes | bytearray):
                    bytes_seen += len(chunk)
                    if bytes_seen > self._max_body_bytes:
                        raise _BodyTooLargeError()
            return message

        async def tracked_send(message: MutableMapping[str, Any]) -> None:
            nonlocal response_started, status_code
            if message.get("type") == "http.response.start":
                response_started = True
                status_code = int(message.get("status", 500))
                hdrs = list(message.get("headers", []))
                hdrs.append((b"x-request-id", req_id.encode("ascii")))
                message = {**message, "headers": hdrs}
            await send(message)

        try:
            await self._app(scope, guarded_receive, tracked_send)
        except _BodyTooLargeError:
            if not response_started:
                await self._send_json(
                    send,
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    "Request body exceeds maximum allowed size.",
                    req_id,
                )
            return

        logger.info(
            "request_id=%s method=%s path=%s status=%s",
            req_id,
            scope.get("method", ""),
            scope.get("path", ""),
            status_code,
        )


class ValueRequest(BaseModel):
    """Batch valuation API request."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    isins: list[str] = Field(min_length=1)
    asof: date

    @field_validator("isins")
    @classmethod
    def _validate_isins(cls, values: list[str]) -> list[str]:
        return [sanitize_text_cell(v, "isin", max_len=32) for v in values]

    @field_validator("asof")
    @classmethod
    def _validate_asof(cls, val: date) -> date:
        if val < MIN_DATE or val > MAX_DATE:
            raise ValueError(f"asof={val} outside valid date bounds.")
        return val


class ComparableDTO(BaseModel):
    """API serialization schema for comparable peer evidence."""

    model_config = ConfigDict(frozen=True)

    isin: str
    weight: float
    age_days: int
    spread_bps: float


class ValuationDTO(BaseModel):
    """API serialization schema for one bond valuation."""

    model_config = ConfigDict(frozen=True)

    isin: str
    asof: date
    status: Literal["OK", "ABSTAIN"]
    price_point: float | None
    price_lo: float | None
    price_hi: float | None
    yield_point: float | None
    yield_lo: float | None
    yield_hi: float | None
    confidence_tier: Literal["HIGH", "MEDIUM", "LOW", "ABSTAIN"]
    abstain_reason: str | None
    comparables: list[ComparableDTO]
    drivers: list[tuple[str, float]]
    nominal_coverage: float
    calibration_segment: str

    @classmethod
    def from_domain(cls, val: Valuation) -> ValuationDTO:
        return cls(
            isin=val.isin,
            asof=val.asof,
            status=val.status,
            price_point=val.price_point,
            price_lo=val.price_lo,
            price_hi=val.price_hi,
            yield_point=val.yield_point,
            yield_lo=val.yield_lo,
            yield_hi=val.yield_hi,
            confidence_tier=val.confidence_tier,
            abstain_reason=val.abstain_reason,
            comparables=[
                ComparableDTO(
                    isin=c.isin,
                    weight=c.weight,
                    age_days=c.age_days,
                    spread_bps=c.spread_bps,
                )
                for c in val.comparables
            ],
            drivers=list(val.drivers),
            nominal_coverage=val.nominal_coverage,
            calibration_segment=val.calibration_segment,
        )


class ValueResponse(BaseModel):
    """Batch valuation API response."""

    model_config = ConfigDict(frozen=True)

    asof: date
    valuations: list[ValuationDTO]


def create_app(
    engine: ValuationEngine | None = None,
    cfg: Settings | None = None,
    *,
    max_body_bytes: int = 1_048_576,
) -> FastAPI:
    """Create a stateless, hardened FastAPI application (CORS closed by default)."""
    settings = cfg if cfg is not None else Settings()
    limiter = _TokenBucketLimiter(settings.rate_limit_per_min)

    app = FastAPI(
        title="Spread-Conformal Valuation API",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        telemetry={"tracing": False, "logs": False, "metrics": False},
    )
    app.add_middleware(
        _SecurityGuardMiddleware,
        max_body_bytes=max_body_bytes,
        limiter=limiter,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "Invalid request payload.", "request_id": req_id},
        )

    @app.exception_handler(SpreadConformalError)
    async def domain_exception_handler(request: Request, exc: SpreadConformalError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc), "request_id": req_id},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error request_id=%s", req_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error.", "request_id": req_id},
        )

    @app.get("/healthz")
    def healthz() -> dict[str, object]:
        """Liveness check reporting package version and engine readiness."""
        return {"status": "ok", "version": __version__, "engine_loaded": engine is not None}

    @app.post("/value", response_model=ValueResponse)
    def value_bonds(req: ValueRequest) -> ValueResponse:
        """Price a bounded batch of ISINs as of `req.asof` using the loaded engine."""
        if len(req.isins) > settings.max_batch:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Batch size {len(req.isins)} exceeds max_batch={settings.max_batch}.",
            )
        if engine is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Valuation engine is not initialized.",
            )
        vals = engine.value(req.isins, req.asof)
        return ValueResponse(
            asof=req.asof,
            valuations=[ValuationDTO.from_domain(v) for v in vals],
        )

    return app
