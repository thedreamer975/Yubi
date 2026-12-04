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
