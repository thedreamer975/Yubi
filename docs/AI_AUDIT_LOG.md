# AI_AUDIT_LOG.md: AI Assistance Audit Log

**Mandatory in SUBMISSION.md §8.** The guidelines require (a) every AI tool used and
(b) at least one real instance where AI produced flawed logic, a wrong assumption, or a subtle bug,
with your **technical diagnosis and fix**. Log these *as they happen*; reconstructing them later is how fake-sounding stories get written, and
reviewers will probe this in the defense.

## 1. Tools used
| Tool / Model | Used for | Modules |
|---|---|---|
| Gemini 4 Hydrogen (Antigravity) | Planning, scaffolding, implementation, tests | M0, M1, M2, M3, M4, M5, M6a, M6b, M6c, M6d, M7, M8 |
| (add others: Copilot, ChatGPT, etc.) | | |

## 2. Flaw log (append every real AI mistake you catch)
Template:
```
### AI-XXX: short title                          Module: Mx   Date:
What the AI produced:      <the flawed code / assumption, in 1-3 lines>
Why it was wrong:          <the underlying math/logic/engineering reason>
How it was detected:       <which test / invariant / manual check caught it>
Fix:                       <what changed; commit SHA>
Lesson / guard added:      <the regression test or rule that prevents recurrence>
```

### Likely places AI goes wrong in this project (watch for them; log real ones only)
- **Day-count edge cases**: 30/360 month-end and Feb-29 rules, ACT/ACT ICMA reference periods.
- **Accrued interest** computed from the wrong previous coupon date at stub periods.
- **Price/yield direction in intervals**: forgetting that the upper spread bound gives the *lower* price.
- **CQR quantile level**: using `1−α` instead of `⌈(n+1)(1−α)⌉/n` (loses the finite-sample guarantee).
- **Data leakage**: a rolling/comparables feature that includes the target day's own trade or future data.
- **Calibrating on training rows** (overconfident intervals; coverage test on the same data passes spuriously).
- **Random k-fold** slipping into a time-series setting.
- **Pickle** for model persistence; **non-deterministic LightGBM** (threads, missing seed).
- **Swallowed solver failures** returning a default yield instead of raising.

### Logged flaws
<!-- Agent: append entries here. At least ONE real entry must exist before submission. -->

### AI-001: Missing ICMA reference period for zero-coupon ACT/ACT bonds   Module: M1   Date: 2026-12-05
What the AI produced:      In `_discount_schedule` (`bond.py`), zero-coupon bonds (`frequency == 0`) called `year_fraction(settle, maturity, daycount)` without passing `ref_start`, `ref_end`, or `freq`, assuming only coupon bonds use `ACT/ACT` ICMA parameters.
Why it was wrong:          `year_fraction(..., "ACT/ACT")` requires a reference period and frequency; omitting them caused every `ACT/ACT` zero-coupon valuation to raise `PricingError` instead of pricing with a notional annual (`f = 1`) ICMA period.
How it was detected:       Caught immediately by `P-2` (`test_pricing_monotone.py[ACT/ACT-0]`) and `P-1` Hypothesis property tests (`test_pricing_roundtrip.py`).
Fix:                       Anchored a notional annual ICMA period `(add_months(maturity, -12), maturity, freq=1)` for zero-coupon `ACT/ACT` bonds in `src/spreadconformal/pricing/bond.py` (documented in `D-012`).
Lesson / guard added:      Property-based tests must always cross-product `frequency=0` with every supported day-count convention, including `ACT/ACT`.

### AI-002: Liquidity score compression starving `LIQ_LOW` Mondrian segment   Module: M6b (fixing M4)   Date: 2026-12-05
What the AI produced:      In `compute_liquidity_features` (`liquidity.py`), `vol_score = log1p(vol_90) / log1p(5e7)` and `0.50 * exp(-days_since / 30)` gave scores > 0.40 even to very sparse bonds, putting 99% of calibration rows into `LIQ_HIGH`/`LIQ_MED`.
Why it was wrong:          `log1p(1e5) / log1p(5e7)` is already ~0.65, so raw log-ratio compressed low-volume bonds upward; `LIQ_LOW` received too few rows (`< n_min`), causing `LIQ_LOW` segments to fall back to `POOLED` and inverting `w_med < w_low`.
How it was detected:       Caught by invariant `M-5` (`test_width_vs_liquidity.py`) and diagnostic inspection of `MondrianCQR.segment_counts`.
Fix:                       Rescaled recency (`exp(-days / 15)`), 90d count (`count / 60`), and relative log-volume (`log1p(vol / 1e5) / log1p(500)`) with `0.35`/`0.65` tier cutoffs (`src/spreadconformal/features/liquidity.py`).
Lesson / guard added:      Inspect actual Mondrian bucket counts in calibration; `M-5` stress test verifies monotonic interval widening across `LIQ_HIGH -> LIQ_MED -> LIQ_LOW`.

### AI-003: Deadlocking `@app.middleware("http")` body read and FastAPI NativeTelemetry crash   Module: M7   Date: 2026-12-05
What the AI produced:      Used `@app.middleware("http")` calling `await request.body()` before `call_next(request)` and instantiated `FastAPI(...)` with default native telemetry enabled.
Why it was wrong:          Reading `request.body()` inside Starlette `BaseHTTPMiddleware` blocks the wrapped `receive` stream when downstream handlers read JSON; additionally `fastapi==0.165.1` `NativeTelemetry` calls `opentelemetry._logs.get_logger()` with 3 positional args incompatible with `opentelemetry-api==1.46.0`.
How it was detected:       Caught by `S-1` (`tests/security/test_api_hardening.py`) hanging in `TestClient` and then raising `TypeError` on `/healthz`.
Fix:                       Replaced `@app.middleware("http")` with pure ASGI `_SecurityGuardMiddleware` wrapping `receive` without buffering, and passed `telemetry={"tracing": False, "logs": False, "metrics": False}` in `src/spreadconformal/api/app.py`.
Lesson / guard added:      Use pure ASGI middleware for streaming body-size caps and test endpoints via `TestClient` in `test_api_hardening.py`.

### AI-004: Missing `__main__` entrypoint guard in `cli.py`   Module: M8 (fixing M7)   Date: 2026-12-05
What the AI produced:      When refactoring `src/spreadconformal/cli.py` in M7, omitted the trailing `if __name__ == "__main__": raise SystemExit(main())` block while tests only called `cli.main([...])` directly.
Why it was wrong:          `python -m spreadconformal.cli run` (used by `scripts/gate.py run`, `Makefile`, and `Dockerfile` `CMD`) imported `cli.py` and exited `0` silently without executing `main()` or generating outputs.
How it was detected:       Caught immediately when running `scripts/gate.py run` (`WALL_SEC=2.55s` with missing `outputs/summary.json`) during M8 verification.
Fix:                       Restored `if __name__ == "__main__": raise SystemExit(main())` in `src/spreadconformal/cli.py` and added `test_cli_module_entrypoint_executes_main` via `subprocess.run` in `tests/integration/test_one_command.py`.
Lesson / guard added:      Always test CLI entrypoints via `python -m <pkg>.cli` subprocess invocation in addition to calling `main()` in-process.

## 3. Submission summary (fill at M9; keep within the 800-word SUBMISSION limit)
- Tools: Gemini 4 Hydrogen (Antigravity) across M0–M9.
- Flaw highlighted in SUBMISSION.md: `AI-002` (liquidity volume score compression starving `LIQ_LOW` in Mondrian CQR, caught by `M-5` and fixed by re-anchoring volume to `1e5` and tightening recency half-life to 15 days), with references to `AI-001`, `AI-003`, and `AI-004`.
