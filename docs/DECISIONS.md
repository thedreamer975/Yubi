# DECISIONS.md: Architecture Decision Log

Every non-trivial choice goes here with its rationale and trade-off. This feeds `SUBMISSION.md` §2 and §7
and is your **defense-round cheat sheet**. Append only; if a decision is reversed, add a new entry that supersedes the old one.

Format:
```
## D-XXX: Title            [Status: ACCEPTED | SUPERSEDED by D-YYY]   Date | Module
Context: ...
Decision: ...
Alternatives considered: ...
Trade-offs / consequences: ...
```

---

## D-001: Model credit spread over the curve, not price   [ACCEPTED]   M2
**Context:** Price is a non-linear, convex function of yield and drifts to par near maturity.
**Decision:** Target = spread (bps) over a fitted NSS government curve; convert back to price at the end.
**Alternatives:** Regress price directly; regress yield directly.
**Trade-offs:** Needs a good curve fit (extra error source). But spread is far more stationary, comparable across tenors, and the monotone spread→price map transfers conformal coverage **exactly** to price space.

## D-002: Conformalized Quantile Regression instead of Gaussian ±1.96σ   [ACCEPTED]   M6a
**Context:** Errors are heteroscedastic and fat-tailed; Gaussian intervals under-cover.
**Decision:** CQR on LightGBM quantiles gives distribution-free, finite-sample marginal coverage.
**Alternatives:** Gaussian residual intervals; bootstrap; quantile regression alone; Bayesian GP.
**Trade-offs:** Needs a held-out calibration block (less training data). Guarantee is marginal and assumes exchangeability, so we add Mondrian (segments) and ACI (drift).

## D-003: Mondrian calibration by rating bucket × liquidity tier   [ACCEPTED]   M6b
**Decision:** Per-segment `Q_k`, with pooled fallback if n < `N_MIN_SEGMENT` (30).
**Trade-offs:** More segments mean better conditional validity but noisier `Q_k`. The fallback prevents fake precision.

## D-004: Abstention is a first-class output   [ACCEPTED]   M6c
**Decision:** Return `ABSTAIN` plus a reason code rather than a low-confidence number.
**Trade-offs:** Lower coverage of the universe (abstention rate is reported), but coverage-on-answered is honest. Aligns with "mathematically sound confidence metrics".

## D-005: Time-ordered splits only (train → calibrate → test)   [ACCEPTED]   M8
**Decision:** Walk-forward expanding window. No random k-fold anywhere.
**Rationale:** Random splits leak future information and inflate coverage; the challenge explicitly tests out-of-sample generalization.

## D-006: LightGBM with fixed seed, deterministic flags, text-format persistence   [ACCEPTED]   M5
**Rationale:** Fast, strong on tabular data, native quantile objective, reproducible. Pickle rejected for security reasons (arbitrary code execution on load).

## D-007: Synthetic generator with known ground truth   [ACCEPTED]   M3
**Rationale:** Evaluation data format and content are unknown. Synthetic data lets us prove coverage, stress regime shifts, and run `make run` offline. Real-data adapter is provided via column mapping.

## D-008: Python 3.11, float64, tolerances instead of Decimal   [ACCEPTED]   M1
**Rationale:** Throughput and numpy vectorization. Pricing parity is tested to 1e-8, which is adequate for valuation (not settlement). Revisit if "exact numerical parity" is requested at defense: show that Decimal is a drop-in for `clean_price` on single-bond paths.

## D-009: Day-count default ACT/365F; compounding periodic at coupon frequency   [ACCEPTED]   M1
**Rationale:** Common for Indian corporate bonds. 30/360, ACT/360, 30E/360, ACT/ACT are supported per bond. Confirm with sample data if provided.

## D-010: Priority tiers A/B/C with deadline-driven descoping   [ACCEPTED]   Process
**Rationale:** Hard deadline. Tier A (pricing, curve, data, features, model, CQR, engine, CLI, eval, hardening) must ship; Tier B (Mondrian, abstention, API, HTML report) next; Tier C (ACI, shocks) if time remains.

---
<!-- Agent: append new decisions below. -->

## D-011: Python 3.12.6 parity, derived CODE_STYLE.md, and cross-platform gate runner   [ACCEPTED]   2026-12-05 | M0
**Context:** Target environment runs Windows with Python 3.12.6 and lacks `make`, `uv`, `docker`, and an attached `docs/CODE_STYLE.md`.
**Decision:** (1) Pin `.python-version` to `3.12.6` and `Dockerfile` to `python:3.12.6-slim` while keeping Python 3.11-compatible syntax (`requires-python = ">=3.11,<3.13"`, `ruff`/`mypy` target `py311`); (2) derive `docs/CODE_STYLE.md` directly from `docs/AGENT_INSTRUCTIONS.md` §2; (3) add `scripts/gate.py` mirrored by `Makefile` so every gate target runs identically on Windows and Linux CI; (4) run `pip-audit --no-deps --disable-pip -r requirements.lock` because all transitives are already locked with hashes.
**Alternatives considered:** Installing Python 3.11 alongside 3.12 or duplicating shell logic in PowerShell scripts.
**Trade-offs / consequences:** Local `.venv` and Docker runtime use matching 3.12.6 ABI; `docker build` remains verified statically and via CI rather than locally until Docker is installed.

## D-012: Pricing conventions (ICMA street discounting, zero-coupon f=1, 30U/360 EOM, accrued cap)   [ACCEPTED]   2026-12-05 | M1
**Context:** Implementing deterministic pricing across 5 day-count conventions (`ACT/365F`, `ACT/360`, `30/360`, `30E/360`, `ACT/ACT`) and zero-coupon/stub bonds revealed convention ambiguities around par pricing (P-5), 184-day half-year accrued bounds (P-6), and zero-coupon `ACT/ACT` reference periods.
**Decision:** (1) Coupon bond discounting uses ICMA street convention `tau_k = (w + k) / f` where `w` is the remaining fraction of the current coupon period; (2) zero-coupon bonds use `f = 1` and, under `ACT/ACT`, anchor a notional annual ICMA period at `maturity_date`; (3) `30/360` implements ISDA 30U/360 with end-of-February rule; (4) `accrued_interest` is capped at `period_coupon` so `0 <= accrued <= one coupon` holds on 184-day `ACT/365F`/`ACT/360` half-years.
**Alternatives considered:** Uncapped `actual_days / 365` accrued (breaks P-6 on 184-day periods) or raw `year_fraction(settle, cf)` discounting (breaks P-5 par pricing on `ACT/365F`).
**Trade-offs / consequences:** Satisfies P-1 through P-9 across all 5 conventions while matching standard ICMA/FIMMDA bond math within valuation tolerance.

## D-013: NSS continuous discounting and < 6 point NS fallback   [ACCEPTED]   2026-12-05 | M2
**Context:** Fitting NSS on sparse G-sec curves (`< 6` tenors) can become underdetermined, and discount factors require a clean compounding convention.
**Decision:** (1) `Curve.df(t)` uses continuous compounding `exp(-(y(t)/100) * t)`; (2) inputs with `< 6` tenor points fall back to 4-parameter Nelson-Siegel (`beta3 = 0`), adding `1e-4 * beta2` ridge regularization when `<= 3` points; (3) multi-start `least_squares` (4 seeded starts) stops early when residual cost `< 1e-12` for sub-second fitting.
**Alternatives considered:** Fitting full 6-parameter NSS on 2-5 points (overfits/ill-conditioned) or fixed 8-start exhaustive runs (>10s per fit).
**Trade-offs / consequences:** Recovers synthetic NSS curves well within 1 bp (`< 0.01%`) while keeping `fit_nss` fast and deterministic.

## D-014: Synthetic Student-t heteroscedastic process and raw CSV injection defense   [ACCEPTED]   2026-12-05 | M3
**Context:** Ground-truth synthetic spreads must exhibit realistic illiquidity-driven fat tails and heteroscedasticity, while CSV ingestion must block formula injection without breaking negative numeric yields.
**Decision:** (1) `generate_synthetic` models spread noise with Student-t (`df=4`) scaled by `3.5 + 24*(1 - L_b) + 1.2*rating_rank` and stratified liquidity `L_b` across `[0.08, 0.95]`, with daily trade probability `0.03 + 0.72 * L_b^1.5`; (2) `sanitize_text_cell` checks raw string prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`) both before and after NFC normalization/stripping on text fields only, leaving numeric fields (`ytm`) free to take negative values.
**Alternatives considered:** Gaussian synthetic residuals or stripping whitespace before checking `\t`/`\r` prefixes.
**Trade-offs / consequences:** Properly stresses conformal coverage in the tails and prevents `\t=cmd` formula smuggling while supporting negative yields.

## D-015: Strict `< asof` curve & trade filtering and Kish ESS comparables   [ACCEPTED]   2026-12-05 | M4
**Context:** Preventing future leakage (F-1) requires ensuring neither trades nor benchmark curve observations at or after `asof` influence feature construction, while sparse peers require an explicit sample-size measure.
**Decision:** (1) `features.build` and `features.comparables` strictly filter both trades and curves to `date < asof` (even when pre-fitted `curves_by_date` is supplied); (2) peer comparables take each eligible peer's latest trade `< asof` weighted by `exp(-age * ln(2)/halflife) * similarity`, summarizing evidence with Kish `ESS = (sum w)^2 / sum(w^2)`; (3) ratings map into 3 Mondrian buckets (`AAA_AA`, `A`, `BBB_HY`) crossed with 3 liquidity tiers (`LIQ_LOW`, `LIQ_MED`, `LIQ_HIGH`).
**Alternatives considered:** Using `asof`'s curve inside `features.build` (would fail F-1 when curve at `asof` is perturbed) or weighting all historical trades per peer (allows one liquid peer to dominate ESS).
**Trade-offs / consequences:** Guarantees F-1 and F-2 strictly while keeping feature builds fast via pre-indexed latest trades.

## D-016: LightGBM quantile rearrangement, single-thread determinism, and median matrix baseline   [ACCEPTED]   2026-12-05 | M5
**Context:** Independently trained quantile boosters can occasionally cross on sparse rows, multi-threaded LightGBM introduces non-determinism, and heavy-tailed Student-t spreads distort sample means.
**Decision:** (1) Enforce `q_lo <= q_med <= q_hi` via row-wise sorting rearrangement; (2) pin `num_threads=1`, `deterministic=True`, `force_row_wise=True`, and all LightGBM seeds for bitwise reproducibility (`B-2`), persisting boosters solely as LightGBM text files (`B-3`); (3) use median spread per `(rating_bucket, tenor_bucket)` in `MatrixPricingBaseline` for outlier robustness.
**Alternatives considered:** Multi-output neural quantile network or sklearn `joblib` persistence (rejected for complexity and pickle security risks).
**Trade-offs / consequences:** Single-threaded training is slightly slower on large datasets (~100ms for sample sizes) in exchange for exact bitwise reproducibility and safe text-only persistence.

## D-017: Exact Decimal CQR quantile index and coverage-preserving order fix   [ACCEPTED]   2026-12-05 | M6a
**Context:** Floating-point arithmetic on `(n + 1) * (1 - alpha)` can overshoot exact integers (e.g. `1 - 0.7 = 0.30000000000000004`), and negative CQR corrections `Q < 0` can push `q_lo - Q` above `q_med`.
**Decision:** (1) Compute `k = ceil((n + 1) * (1 - alpha))` using `Decimal` and return `sorted_scores[k - 1]` (or `+inf` when `k > n`); (2) in `apply_cqr`, when `q_med` is supplied, widen bounds via `min(q_lo - Q, q_med)` and `max(q_hi + Q, q_med)` so `M-1` (`lo <= point <= hi`) holds without ever reducing coverage.
**Alternatives considered:** `np.quantile` with float64 `1 - alpha` (subject to IEEE-754 rounding jumps at exact boundaries).
**Trade-offs / consequences:** Exact finite-sample CQR level and strict interval ordering at zero runtime cost.

## D-018: Calibrated liquidity tier cutoffs and Mondrian segment width tracking   [ACCEPTED]   2026-12-05 | M6b
**Context:** Initial liquidity scoring (`log1p(vol)/log1p(5e7)`, 30d recency) compressed sparse bonds into `LIQ_MED`/`LIQ_HIGH`, leaving `LIQ_LOW` below `n_min` (logged as `AI-002`).
**Decision:** Rescaled `liquidity_score` (`0.35*exp(-days/15) + 0.45*min(1, count_90/60) + 0.20*min(1, log1p(vol_90/1e5)/log1p(500))`) with `0.35`/`0.65` tier thresholds, and stored calibrated `segment_median_widths` on `MondrianCQR` for M6c confidence tiering.
**Alternatives considered:** Quantile-binning liquidity scores on the training fold (breaks stateless per-bond feature computation).
**Trade-offs / consequences:** Well-balanced `LIQ_LOW`/`LIQ_MED`/`LIQ_HIGH` counts (`>= n_min`) and strict widening of intervals as liquidity drops (`M-5`).

## D-019: Combined box + Mahalanobis support bounds and priority abstention rules   [ACCEPTED]   2026-12-05 | M6c
**Context:** Extrapolating quantile GBDTs to unseen regimes (e.g. 45Y tenors or off-manifold feature combinations) or thin/stale evidence yields misleadingly confident intervals.
**Decision:** (1) `fit_support`/`check_support` combines per-feature `[min - 15% span, max + 15% span]` bounds with a regularized Mahalanobis ellipsoid (`1e-3 * I` ridge); (2) `decide_abstain` evaluates rules in strict priority (`INVALID_INPUT` -> `CALIB_SEGMENT_TOO_SMALL` -> `NO_COMPARABLES` -> `STALE_DATA` -> `OUT_OF_SUPPORT` -> `LOW_ESS` -> `INTERVAL_TOO_WIDE`) and tiers answered bonds (`HIGH`/`MEDIUM`/`LOW`) by liquidity tier and width ratio relative to segment median.
**Alternatives considered:** Isolation forest (heavier dependency/tuning) or univariate range checks alone (misses correlated off-manifold inputs).
**Trade-offs / consequences:** Fast, deterministic OOD detection with explicit, auditable reason codes on every abstention.

## D-020: ACI `[0.0, 0.99]` clipping bounds for exact O(1/(gamma*T)) shift guarantee   [ACCEPTED]   2026-12-05 | M6d
**Context:** Clipping `alpha_t` at a positive floor like `0.01` can prevent ACI from widening enough under extreme regime jumps where even the 99th calibration residual under-covers.
**Decision:** Default `ACI` bounds to `[0.0, 0.99]` so `alpha_t <= 0` triggers infinite interval/abstention (`err_t = 0`), restoring `alpha_{t+1}` upward cleanly and preserving Gibbs & Candès's exact `O(1/(gamma*T))` miscoverage bound (`M-9`).
**Alternatives considered:** Clipping `alpha_t` to `[0.01, 0.50]` (can violate finite-sample shift bound on large jumps).
**Trade-offs / consequences:** Guaranteed long-run miscoverage control under arbitrary shifts while allowing `gamma` tuning via `Settings.aci_gamma`.

## D-021: Pure ASGI security middleware and chronological engine fit split   [ACCEPTED]   2026-12-05 | M7
**Context:** Starlette `BaseHTTPMiddleware` deadlocks on body inspection, and `ValuationEngine.fit` must never leak future or training rows into calibration.
**Decision:** (1) Enforce body-size limits, token-bucket rate limiting, and `X-Request-ID` in pure ASGI `_SecurityGuardMiddleware` with `telemetry` disabled cleanly (`AI-003`); (2) `ValuationEngine.fit` groups observed trades strictly `< asof` by `trade_date`, builds features for each date `td` using only `< td` data, and splits whole date blocks chronologically into train (65%) and held-out calibration (35%); (3) CLI `value` re-instantiates `Settings(...)` after `--alpha`/`--seed` overrides so range validation always runs.
**Alternatives considered:** `BaseHTTPMiddleware` or row-level random train/cal split.
**Trade-offs / consequences:** Prevents Starlette deadlocks, guarantees zero calibration leakage, and preserves strict Pydantic startup validation on CLI overrides.

## D-022: OOD scale floor for macro drift and inline-SVG self-contained report   [ACCEPTED]   2026-12-05 | M8
**Context:** A narrow 45-day training window yields tight min-max spans on slowly varying macro features (`curve_level_pct`, `age_years`), flagging 50% of normal walk-forward test rows as `OUT_OF_SUPPORT`; additionally, HTML reports must work completely offline.
**Decision:** (1) Set `fit_support` margin floor to `0.35 * max(max - min, 0.25 * max(|mean|, 1.0))` (retaining `OUT_OF_SUPPORT` for extreme inputs like 45Y tenors while reducing walk-forward abstention from 50.3% to 8.4%); (2) render `report.html` with pure inline SVG charts and zero external CSS/JS/CDN assets.
**Alternatives considered:** Dropping macro features from `fit_support` or embedding matplotlib PNGs (slower and adds extra runtime dependency).
**Trade-offs / consequences:** Fast (< 5 ms) deterministic reporting and calibrated abstention (`8.4%` abstention, `90.2%` answered coverage).
