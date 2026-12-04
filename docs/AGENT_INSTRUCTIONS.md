# AGENT_INSTRUCTIONS.md: How You Must Work

You are a **senior engineer** building Spread-Conformal under a hard deadline.
Quality, correctness and reproducibility beat feature count. A smaller system that is
provably correct wins over a bigger one that is flaky.

---

## 1. The Module Loop (follow for EVERY module, no exceptions)

```
 ┌─► 1. ORIENT      read PROGRESS.md, this file's spec for the module, INVARIANTS.md rows
 │   2. PLAN        mark module IN_PROGRESS in PROGRESS.md; write a 5-10 line plan there
 │   3. TESTS FIRST write tests for the module's invariants + edge cases (they fail)
 │   4. IMPLEMENT   smallest correct implementation; type-hinted; docstrings with formulas
 │   5. GATE        make gate  (ruff, mypy --strict on module, pytest, bandit, pip-audit)
 │   6. ITERATE ────┘ if ANY check fails: diagnose, fix, re-run 5. Log each failed iteration
 │                    in PROGRESS.md. Repeat until fully green.
 │   7. INTEGRATE   run integration test against all previously DONE modules
 │   8. SECURITY    walk the module through docs/SECURITY.md checklist; fix findings
 │   9. DOCUMENT    update PROGRESS.md, INVARIANTS.md status, DECISIONS.md, AI_AUDIT_LOG.md
 │  10. COMMIT      one commit for the module; push; record SHA in PROGRESS.md
 └─  11. NEXT       only now pick up the next module
```

### Stop-loss rules (deadline protection)
- **Same failure 3 times in a row**: stop, write a diagnosis in PROGRESS.md, then either
  (a) simplify the approach, or (b) descope the feature. Record the decision in `DECISIONS.md`. Never sink an hour into one bug.
- **Never leave `main` red.** Work on branch `mN-name`; merge to `main` only when the gate is green.
- **Every ~2 hours** (or each module end) push, so a frozen SHA always exists.
- If time is running out, jump to **Module 9 (Hardening and Submission)** and descope Tier C items.

### Definition of Done (per module)
- [ ] All tests for the module pass, including its invariants in `INVARIANTS.md`
- [ ] `make gate` is fully green (lint, types, tests, security)
- [ ] Integration test with previous modules passes
- [ ] Coverage for the module ≥ 90% lines (≥ 95% for `pricing/` and `conformal/`)
- [ ] Security checklist passed
- [ ] `PROGRESS.md` updated (built, tested, failed, fixes, SHA)
- [ ] Pushed to GitHub

---

## 2. Engineering standards

| Area | Rule |
|---|---|
| Language | Python 3.11, pinned. `numpy`, `scipy`, `pandas`, `lightgbm`, `pydantic`, `fastapi`, `uvicorn`, `pytest`, `hypothesis`, `ruff`, `mypy`, `bandit`, `pip-audit` |
| Pinning | Exact versions (`==`) in `requirements.lock` (generate with `pip-compile --generate-hashes` or `uv pip compile`). Dockerfile pins the base image by digest or exact tag |
| Structure | `src/spreadconformal/<module>/`, with one responsibility per file |
| Typing | Full type hints; `mypy --strict`; dataclasses or pydantic for all contracts |
| Numerics | `float64` throughout. No hidden randomness: all RNG via a passed-in `np.random.Generator` seeded explicitly |
| Errors | Typed exceptions (`PricingError`, `DataValidationError`, `InsufficientEvidence`). Never bare `except`. Never return silent NaN |
| Logging | `logging` module, structured, no PII, no secrets, no raw file contents |
| Purity | Pricing and conformal functions are pure and deterministic. I/O only in `data/`, `api/`, `cli.py`, `eval/report.py` |
| Docs | Every public function has a docstring with the formula or convention it implements |
| Commits | Conventional: `feat(pricing): ...`, `test(conformal): ...`, `fix(curve): ...`, `docs: ...` |
| Anti-overfit | No constants tuned to the sample data. Hyperparameters live in `config.py` and are chosen via time-ordered CV, never on the test fold |

### Repository layout (final target)
```
yubi-challenge-spread-conformal/
├── README.md  SUBMISSION.md  Dockerfile  Makefile  pyproject.toml  requirements.lock
├── CLAUDE.md  PROGRESS.md
├── docs/  (PROBLEM, AGENT_INSTRUCTIONS, ARCHITECTURE, INVARIANTS, SECURITY, DECISIONS, AI_AUDIT_LOG)
├── data/sample/            # tiny sample CSVs (generated, reproducible, < 1 MB)
├── src/spreadconformal/
│   ├── config.py  errors.py
│   ├── pricing/    daycount.py schedule.py bond.py solver.py
│   ├── curve/      nss.py fit.py
│   ├── data/       schema.py loader.py validation.py synthetic.py
│   ├── features/   build.py comparables.py liquidity.py
│   ├── models/     quantile_gbm.py baselines.py
│   ├── conformal/  cqr.py mondrian.py aci.py abstain.py
│   ├── engine/     types.py valuation.py
│   ├── eval/       walkforward.py metrics.py shocks.py report.py
│   ├── api/        app.py
│   └── cli.py
└── tests/  unit/  invariants/  integration/  security/  conftest.py
```

---

## 3. Module specifications

Priority tiers: **A = must ship**, **B = differentiators (ship if A is green)**, **C = nice-to-have**.
Module order is strict. Exact function signatures are in `docs/ARCHITECTURE.md`.

### M0. Scaffold and tooling (Tier A)
**Goal:** a reproducible, CI-green empty skeleton.
- Create the layout, `pyproject.toml`, `.python-version`, `requirements.in` / `requirements-dev.in` with hashed `requirements.lock` / `requirements-dev.lock`, `.env.example`, `config.py` (pydantic-settings `Settings`), `Makefile` (targets in CLAUDE.md), `Dockerfile` (multi-stage, non-root user, no cache), `.gitignore`, `.dockerignore`, pre-commit config, GitHub Actions running `make gate`. **Follow `docs/DEPENDENCIES_AND_CONFIG.md` exactly.**
- `make run` may be a stub that prints "ok" at this stage.
- **Tests:** a smoke test that imports the package.
- **Done when:** `docker build` succeeds from a clean clone; `make gate` green.

### M1. Pricing core (Tier A)
**Goal:** exact deterministic bond math.
- `daycount.py`: ACT/365F, ACT/360, 30/360 (US bond basis), 30E/360, ACT/ACT (ICMA). Function `year_fraction(d1, d2, convention, ...)`.
- `schedule.py`: coupon schedule generator (annual, semi, quarterly, monthly, zero) backward from maturity; stub-period handling; business-day adjustment (following or none, configurable).
- `bond.py`: `Bond` frozen dataclass; `cashflows(bond, settle)`; `accrued_interest`; `dirty_price(y)`; `clean_price(y)`; Macaulay/modified duration; convexity; DV01.
- `solver.py`: `yield_from_price` via bracketed Brent solver, with Newton polish; fail loudly on no-bracket.
- **Edge cases:** settle on coupon date, settle after last coupon, zero-coupon, 1-period-left bond, negative/zero yield, Feb-29, month-end schedules, maturity ≤ settle (raise `PricingError`).
- **Invariants:** P-1 … P-9.
- **Property tests (hypothesis):** random valid bonds, round-trip and monotonicity.

### M2. Yield curve (Tier A)
**Goal:** risk-free benchmark curve and spread arithmetic.
- `nss.py`: Nelson-Siegel-Svensson function `y(t; β0, β1, β2, β3, τ1, τ2)`, discount factors, and parameter-bound enforcement.
- `fit.py`: fit NSS to G-sec par/zero yields via constrained least squares (`scipy.optimize.least_squares`, multi-start for stability); returns `Curve` object with `.yield_at(t)` and `.df(t)`.
- `spread(bond_yield, curve, tenor)` and `yield_from_spread`.
- **Edge cases:** few input points (fall back to NS), flat curve, inverted curve, t → 0.
- **Invariants:** C-1, C-2.

### M3. Data layer and synthetic generator (Tier A)
**Goal:** safe ingestion plus ground-truth data to prove calibration.
- `schema.py`: pydantic models for `BondStatic`, `Trade`, `MarketSnapshot`.
- `loader.py`: CSV adapter with **column-mapping config** (the evaluation file format is unknown). Size/row limits; rejects formulas in cells (`=`, `+`, `-`, `@` prefix in text fields) to block CSV injection.
- `validation.py`: collects ALL errors, not just the first; reports row numbers; never raises on a single bad row unless `strict=True`.
- `synthetic.py`: generates N bonds × T days with a **known generative process**: spread = f(rating, tenor, sector) + issuer random effect + liquidity premium + AR(1) market factor + **heteroscedastic, fat-tailed (Student-t) noise** that grows as liquidity falls. Trades are sparse, driven by a liquidity score. Optional **regime shocks** (rate shock, credit-event jump). Fully seeded.
- **Why it matters:** this is how we *prove* coverage (we know the truth), and it is our fallback if no real data is provided.
- **Invariants:** D-1 … D-4.

### M4. Features and comparables (Tier A)
**Goal:** leak-free feature matrix.
- `liquidity.py`: days since last trade, trade count in 30/90d, traded volume, liquidity score in [0,1].
- `comparables.py`: for target bond *b* at date *t*, find peers (same or adjacent rating, similar tenor, same sector preferred); weight by `exp(-age/halflife) × similarity`; output weighted peer-spread estimate **plus effective sample size**.
- `build.py`: feature matrix: rating (ordinal), sector, tenor, coupon, issuer-level stats, liquidity features, comparables spread, comparables ESS, market-factor proxy.
- **Leakage rule (critical):** features for (bond, date t) use **only data with timestamp ≤ t − 0** (strictly known at time of valuation). Own-trade on day t is the *label*, never a feature.
- **Invariants:** F-1 (no future leakage), F-2 (determinism).

### M5. Base model (Tier A)
**Goal:** quantile predictions of spread.
- `quantile_gbm.py`: LightGBM, objective `quantile` for `α/2` and `1-α/2` (plus median for the point estimate). Fixed seed, `deterministic=True`, `force_row_wise=True`, `n_jobs` pinned for reproducibility.
- `baselines.py`: (a) last traded price (carry spread forward, re-price), (b) matrix pricing (rating×tenor-bucket mean spread). Used in benchmarks.
- Persist models as **LightGBM text format only. Never pickle.**
- **Invariants:** B-1 (quantile ordering after monotone fix-up), B-2 (determinism).

### M6a. Conformalized Quantile Regression (Tier A)
**Goal:** finite-sample coverage.
- `cqr.py`: calibration scores `E_i = max(q_lo(x_i) − y_i, y_i − q_hi(x_i))`; correction `Q = quantile(E, ⌈(n+1)(1−α)⌉/n)`; interval `[q_lo − Q, q_hi + Q]`.
- Calibration set is a **time-ordered, held-out block after the training block, before the test block**. Never reuse training rows.
- Handle `n` too small for the requested α (return infinite correction → triggers abstention).
- **Invariants:** M-1, M-3.

### M6b. Mondrian (per-segment) calibration (Tier B, high value)
- `mondrian.py`: partition by (rating bucket × liquidity tier); compute `Q_k` per segment; **fallback to pooled `Q` if segment n < n_min** (config, default 30); record which was used.
- **Invariants:** M-4, M-5.

### M6c. Abstention and confidence tiers (Tier B, high value)
- `abstain.py`: rules, each yielding a reason code: `NO_COMPARABLES`, `LOW_ESS`, `STALE_DATA`, `OUT_OF_SUPPORT` (feature outside training range, via per-feature quantile bounds / Mahalanobis on numeric features), `INTERVAL_TOO_WIDE`, `CALIB_SEGMENT_TOO_SMALL`, `INVALID_INPUT`.
- Tiering: HIGH / MEDIUM / LOW by interval width relative to segment median and liquidity tier.
- **Invariants:** M-7.

### M6d. Adaptive Conformal Inference (Tier C)
- `aci.py`: online update `α_{t+1} = α_t + γ(α − err_t)`, with `err_t = 1[y_t ∉ interval_t]`, α clipped to a valid range; γ configurable (default 0.005-0.02).
- Used in walk-forward and the shock experiments.
- **Invariants:** M-9.

### M7. Valuation engine, CLI, API (Tier A for engine and CLI; Tier B for API)
- `engine/valuation.py`: orchestrates curve → features → model → conformal → abstain → price conversion. **Converts spread interval to price interval via the monotone price(yield) map; since price is decreasing in yield, the upper spread maps to the lower price.** Guarantees `price_lo ≤ price_point ≤ price_hi`.
- `cli.py`: `value --bonds X.csv --trades Y.csv --curve Z.csv --asof DATE --out out.json`.
- `api/app.py`: FastAPI `POST /value`, `GET /healthz`. Pydantic validation, max body size, max batch size, no stack traces to clients, rate limit (simple token bucket).
- **Invariants:** M-2, M-6, S-1.

### M8. Evaluation and report (Tier A for metrics; Tier B for HTML report; Tier C for shocks)
- `walkforward.py`: expanding-window, time-ordered splits (train → calibrate → test), repeated over folds.
- `metrics.py`: coverage (overall and per segment), average width (sharpness), Winkler score, pinball loss, MAE/RMSE vs baselines, abstention rate and **coverage-on-answered**, latency p50/p95/p99 and throughput.
- `shocks.py`: inject +100 bp parallel rate shock and a −X% credit-event jump into test period; compare coverage with and without ACI.
- `report.py`: self-contained HTML: reliability plot, coverage-by-segment table, width-vs-liquidity plot, baseline comparison, shock experiment. Plots are inline SVG/base64 (no external assets).
- **Invariants:** E-1.

### M9. Hardening, packaging, submission (Tier A)
- Full security pass (SECURITY.md). Fresh-clone `docker build && docker run` timing < 3 min. Pin audit.
- `README.md`: architecture flow, one-command run, test commands, repo map.
- `SUBMISSION.md`: **≤ 800 words**, 8-section template (count words with `wc -w`).
- Fill the AI Assistance Audit Log from `docs/AI_AUDIT_LOG.md` (at least one real flaw and its fix).
- Freeze: record the final SHA in `PROGRESS.md`, tag `submission`, **stop pushing**.

---

## 4. How to keep context across sessions and module switches
- `PROGRESS.md` **is the memory.** Its top block ("Session Handoff") must always say: current module, last green SHA, next concrete action, open blockers.
- After finishing ANY work chunk, even mid-module, update the Session Handoff block.
- When resuming: read Session Handoff, run `make gate` to confirm the baseline is green, then continue.
- Never rely on conversation history. If it is not in the repo docs, it does not exist.

## 5. Honesty rules for results
- Report numbers exactly as produced; never tune on the test fold; state the seed and environment.
- If coverage is off-target, say so and explain, rather than hiding it. Reviewers probe this.
- Note the distinction: conformal guarantees are **marginal** and assume exchangeability; under drift we rely on ACI and say so plainly.
- Real AI mistakes get logged in `docs/AI_AUDIT_LOG.md` as they happen (mandatory SUBMISSION section).
