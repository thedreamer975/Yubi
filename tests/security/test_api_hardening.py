"""Security tests for FastAPI hardening: 4xx errors, caps, rate limits, no traces (S-1)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from spreadconformal.api.app import create_app
from spreadconformal.config import Settings
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.engine.valuation import ValuationEngine


def _test_client(
    *, max_batch: int = 5, rate_limit: int = 600
) -> tuple[TestClient, list[str], date]:
    start = date(2025, 1, 1)
    ds = generate_synthetic(n_bonds=20, n_days=65, seed=101, start_date=start)
    asof = start + timedelta(days=60)
    cfg = Settings(
        _env_file=None,
        n_min_segment=15,
        max_batch=max_batch,
        rate_limit_per_min=rate_limit,
        seed=101,
    )
    engine = ValuationEngine.fit(
        ds.snapshot, cfg, seed=101, asof=asof, curves_by_date=ds.true_curves
    )
    app = create_app(engine=engine, cfg=cfg, max_body_bytes=2048)
    return TestClient(app), sorted(ds.snapshot.bonds.keys()), asof


def test_api_healthz_and_valid_valuation() -> None:
    """GET /healthz and valid POST /value return 200 with structured payload."""
    client, isins, asof = _test_client()
    h = client.get("/healthz")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    resp = client.post("/value", json={"isins": isins[:2], "asof": asof.isoformat()})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["valuations"]) == 2
    assert "Traceback" not in resp.text


def test_api_rejects_malformed_oversize_injection_and_rate_limits() -> None:
    """Malformed JSON, batch overflow, oversize body, injection, and burst return 4xx, never 500."""
    client, isins, asof = _test_client(max_batch=2, rate_limit=5)

    # 1. Malformed JSON -> 4xx (422)
    bad_json = client.post(
        "/value", content=b"{not-json", headers={"content-type": "application/json"}
    )
    assert 400 <= bad_json.status_code < 500
    assert "Traceback" not in bad_json.text

    # 2. Batch exceeds max_batch=2 -> 422
    over_batch = client.post("/value", json={"isins": isins[:3], "asof": asof.isoformat()})
    assert 400 <= over_batch.status_code < 500

    # 3. CSV injection / extra field / empty list -> 422
    inj = client.post("/value", json={"isins": ["=cmd|'/C calc'!A0"], "asof": asof.isoformat()})
    assert inj.status_code == 422
    extra = client.post("/value", json={"isins": [isins[0]], "asof": asof.isoformat(), "evil": "x"})
    assert extra.status_code == 422

    # 4. Oversize body > 2048 bytes -> 413
    huge_payload = '{"isins": ["' + ("A" * 3000) + '"], "asof": "2025-03-01"}'
    oversize = client.post(
        "/value", content=huge_payload, headers={"content-type": "application/json"}
    )
    assert oversize.status_code == 413
    assert "Traceback" not in oversize.text

    # 5. Rate limit exceeded -> 429
    statuses = [
        client.post("/value", json={"isins": [isins[0]], "asof": asof.isoformat()}).status_code
        for _ in range(8)
    ]
    assert 429 in statuses
    assert all(code < 500 for code in statuses)
