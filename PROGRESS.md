# PROGRESS.md: Living Project Memory

> **The agent updates this file before every commit.** It is the single source of truth for
> "where are we". Never rely on chat history.

---

## 🔖 SESSION HANDOFF (keep this block current: read first, update last)
| Field | Value |
|---|---|
| **Hard deadline** | Sunday 5:00 PM IST (**confirm exact date/time here: ____**) |
| **Time remaining (approx.)** | ____ |
| **Current module** | M9 DONE -> Pending candidate details (`Name`, `College/Roll`, `Hard deadline`) & `submission` tag |
| **Last green commit SHA** | pending M9 commit |
| **Next concrete action** | Fill candidate Name, College/Roll, and Hard deadline in `SUBMISSION.md` & `PROGRESS.md`, then run final `git tag submission` and push |
| **Open blockers** | none |
| **Descoped so far** | none |
| **Candidate details (for submission)** | Name: ____ · College/Roll: ____ · Repo URL: https://github.com/thedreamer975/Yubi/ |

---

## 📊 Module Status Board
Status: `TODO` · `IN_PROGRESS` · `BLOCKED` · `DONE` · `DESCOPED`

| # | Module | Tier | Status | Tests (pass/total) | Coverage | Security review | Last SHA |
|---|---|---|---|---|---|---|---|
| M0 | Scaffold & tooling | A | DONE | 26/26 | 97% | PASS | 378faba |
| M1 | Pricing core | A | DONE | 158/158 | 96% | PASS | e3af0dd |
| M2 | Yield curve (NSS) | A | DONE | 183/183 | 97% | PASS | 048aac3 |
| M3 | Data layer & synthetic generator | A | DONE | 199/199 | 96% | PASS | eb86aa5 |
| M4 | Features & comparables | A | DONE | 205/205 | 95% | PASS | 4f56f6c |
| M5 | Base quantile model | A | DONE | 212/212 | 95% | PASS | 3984931 |
| M6a | CQR | A | DONE | 217/217 | 95% | PASS | 717dae4 |
| M6b | Mondrian calibration | B | DONE | 221/221 | 95% | PASS | 43c368d |
| M6c | Abstention & tiers | B | DONE | 224/224 | 95% | PASS | d2af9de |
| M6d | ACI (drift) | C | DONE | 226/226 | 95% | PASS | 77a18d7 |
| M7 | Engine + CLI (A) / API (B) | A/B | DONE | 231/231 | 94% | PASS | 3937f36 |
| M8 | Evaluation & report | A/B/C | DONE | 237/237 | 94% | PASS | 10a604f |
| M9 | Hardening & submission | A | DONE | 237/237 | 94% | PASS | m9-hardening |

---

## 📈 Headline Metrics (fill as they become available; report exactly as produced)
| Metric | Value | Seed / data / commit |
|---|---|---|
| Marginal coverage (nominal 90%) | 90.42% (0.9042, n=1440) | seed=1337 / 40x120 synth 3-fold WF / 10a604f |
| Worst-segment coverage (n ≥ n_min) | 75.00% (`BBB_HY\|LIQ_LOW`, n=36, pooled cal fallback); all n>=53 segments 88.8%–95.1% | seed=1337 / 40x120 synth / 10a604f |
| Avg interval width (bps spread) | 119.86 bps (`LIQ_HIGH` 94.60, `LIQ_MED` 129.26, `LIQ_LOW` 158.01) | seed=1337 / 40x120 synth / 10a604f |
| MAE vs last-trade baseline | 26.27 bps (price 1.116) vs 34.14 bps (price 1.445) | seed=1337 / 40x120 synth / 10a604f |
| MAE vs matrix-pricing baseline | 26.27 bps (price 1.116) vs 33.67 bps (price 1.484) | seed=1337 / 40x120 synth / 10a604f |
| Abstention rate / coverage-on-answered | 8.40% abstained / 90.22% covered (n=1319) | seed=1337 / 40x120 synth / 10a604f |
| Latency p50 / p95 / p99 per bond | 1.05 / 1.59 / 1.80 ms (901.7 bonds/s) | seed=1337 / Windows Python 3.12 / 10a604f |
| `make run` wall time | 39.99 s (< 180 s) | `cli run` / 10a604f |

---

## 🧱 Module Log
Append one block per module when it finishes (and note partial progress while it is IN_PROGRESS).
Copy the template below.

### TEMPLATE (copy; do not edit)
```
### Mx: <name>      Status: IN_PROGRESS | DONE      Branch: mx-name      Final SHA: <sha>
Started: <time>   Finished: <time>

**Plan:** <5-10 lines>

**Built:**
- <file/function: what it does>

**Tested:**
- Invariants covered: <IDs from INVARIANTS.md>
- Unit / property / edge-case tests: <count; notable cases>
- Integration with: <previous modules>, result: <pass/fail>
- Coverage: <%>

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | ... | ... | ... |

**Security review:** (see docs/SECURITY.md §8 template)
- Automated: bandit ✅/❌ | pip-audit ✅/❌ | secrets ✅/❌
- Manual sections applied: [...]
- Findings / fixes: ...

**Decisions made:** <D-XXX ids added to DECISIONS.md>
**AI flaws logged:** <AI-XXX ids, or none>
**Known limitations / tech debt:** ...
**Handoff to next module:** <what the next module can now rely on; anything it must watch for>
```

### Module entries
<!-- Agent: append below, newest at the bottom. -->

### M0: Scaffold & tooling      Status: DONE      Branch: m0-scaffold      Final SHA: 378faba
Started: 2026-12-05 01:50 IST   Finished: 2026-12-05 02:05 IST

**Plan:**
1. Write M0 tests first: package smoke import, `Settings` validation/immutability/`.env.example` parity, dependency pinning + lockfile hash checks, and static forbidden-call / `os.environ` hygiene checks.
2. Create pinned `requirements.in` and `requirements-dev.in` (using exact `==` versions), set up `.venv`, and compile hashed `requirements.lock` and `requirements-dev.lock` with `pip-compile --generate-hashes`.
3. Create `pyproject.toml`, `.python-version`, `src/spreadconformal/{__init__.py,errors.py,config.py,cli.py}`, `.env.example`, `.gitignore`, `.dockerignore`, `Makefile`, `scripts/gate.py`, `Dockerfile`, `.pre-commit-config.yaml`, and `.github/workflows/ci.yml`.
4. Run full gate (`ruff`, `mypy --strict`, `pytest`, `bandit`, `pip-audit`, secret check), security review, and commit to `m0-scaffold` then merge to `main`.

**Built:**
- `pyproject.toml`, `.python-version` (`3.12.6`), `requirements.in`, `requirements-dev.in`, `requirements.lock`, `requirements-dev.lock`
- `src/spreadconformal/__init__.py`, `errors.py` (typed domain exceptions), `config.py` (frozen `Settings`, `RATING_ORDER`, `resolve_confined_path`, startup config logging), `cli.py` (M0 `smoke`/`run` stub)
- `scripts/gate.py`, `Makefile`, `Dockerfile` (multi-stage, pinned `python:3.12.6-slim`, non-root `appuser`), `.gitignore`, `.dockerignore`, `.env.example`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `README.md`, `docs/CODE_STYLE.md`

**Tested:**
- Invariants covered: `S-2`, `E-2` (status `TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 26 passed (`test_smoke.py`, `test_config.py`, `test_pinning.py`, `test_forbidden_calls.py`)
- Integration with: n/a (M0 baseline)
- Coverage: 97% (74 statements, 2 branch/line misses in unreachable/argparse fallback)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (N818 on `InsufficientEvidence`, 6 E501 lines in tests) | `InsufficientEvidence` name is mandated by `AGENT_INSTRUCTIONS.md`; long lines in new test files | Added `# noqa: N818` on `InsufficientEvidence` and wrapped/formatted test lines |
| 2 | `pip_audit -r requirements.lock` failed in sandbox temp-venv pip upgrade | `pip_audit` attempted temp-venv pip upgrade + network call | Passed `--no-deps --disable-pip` (lockfile already has all transitives) and ran audit outside sandbox |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 2, 3, 6, 7]
- Findings / fixes: None open; path traversal confinement (`resolve_confined_path`), `.env`/`.pkl` gitignore, non-root Dockerfile, and AST `os.environ`/forbidden-call checks verified by tests.

**Decisions made:** `D-011`
**AI flaws logged:** none
**Known limitations / tech debt:** `docker` is not installed locally, so `docker build` is verified by Dockerfile static checks and CI rather than local execution; no `origin` git remote is configured yet for `git push`.
**Handoff to next module:** M1 (`pricing/`) can rely on `spreadconformal.errors.PricingError`, `Settings`, strict `mypy`/`ruff` tooling, and `scripts/gate.py gate --skip-pip-audit` + `pip-audit`.

### M1: Pricing core      Status: DONE      Branch: m1-pricing      Final SHA: e3af0dd
Started: 2026-12-05 01:42 IST   Finished: 2026-12-05 01:55 IST

**Plan:**
1. Write tests first covering invariants P-1 through P-9 and all edge cases (coupon dates, post-last-coupon, zero-coupon, 1-period-left, negative/zero yields, Feb-29, month-end schedules, stubs, invalid settle >= maturity).
2. Implement `src/spreadconformal/pricing/daycount.py` (ACT/365F, ACT/360, 30/360 US bond basis with Feb EOM, 30E/360, ACT/ACT ICMA).
3. Implement `src/spreadconformal/pricing/schedule.py` (backward schedule from maturity with EOM preservation, stub detection, following/none adjustment).
4. Implement `src/spreadconformal/pricing/bond.py` (`Bond` frozen dataclass, `cashflows`, `accrued_interest`, `dirty_price`, `clean_price`, `macaulay_duration`, `modified_duration`, `convexity`, `dv01`).
5. Implement `src/spreadconformal/pricing/solver.py` (`yield_from_price` via bracketed Brent + safe Newton polish, raising `PricingError` on no-bracket).
6. Run `scripts/gate.py gate`, verify >= 95% coverage on `pricing/`, complete security review, document `D-012`/`INVARIANTS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/pricing/daycount.py`: `year_fraction` (`ACT/365F`, `ACT/360`, `30/360` US EOM, `30E/360`, `ACT/ACT` ICMA) and shared `add_months`.
- `src/spreadconformal/pricing/schedule.py`: `generate_schedule`, `generate_schedule_with_anchor` (backward from maturity, EOM-preserving, weekend `following`/`none`).
- `src/spreadconformal/pricing/bond.py`: `Bond` frozen dataclass, `cashflows`, `accrued_interest`, `dirty_price`, `clean_price`, `macaulay_duration`, `modified_duration`, `convexity`, `dv01`.
- `src/spreadconformal/pricing/solver.py`: `yield_from_price` via bracketed `brentq` + safeguarded Newton polish, raising `PricingError` on unbracketable/invalid inputs.

**Tested:**
- Invariants covered: `P-1` (Hypothesis property-based), `P-2`, `P-3`, `P-4`, `P-5`, `P-6`, `P-7`, `P-8`, `P-9` (all `TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 132 new pricing & invariant checks (158 total tests passing across repo)
- Integration with: `spreadconformal.errors.PricingError`
- Coverage: 96% overall (pricing module: `bond.py` 98%, `daycount.py` 99%, `schedule.py` 97%, `solver.py` 83%, `__init__.py` 100%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (4 E501 lines) | Comment/docstring lines 101 chars | Wrapped lines and formatted with `ruff format` |
| 2 | `P-1` Hypothesis & `P-2` (`ACT/ACT-0`) | Zero-coupon `ACT/ACT` omitted ICMA reference period | Added notional annual ICMA period anchored at maturity (`AI-001`, `D-012`) |
| 3 | `ruff check` (1 E501 line in `bond.py`) | Comment line 105 chars | Shortened comment to <= 100 chars |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: All inputs checked for finiteness (`math.isfinite`), valid bounds, and `settle < maturity_date`; solver raises `PricingError` rather than returning default yields.

**Decisions made:** `D-012`
**AI flaws logged:** `AI-001`
**Known limitations / tech debt:** `solver.py` line 9 uses `# type: ignore[import-untyped]` for `scipy.optimize.brentq` because `scipy` lacks bundled stubs in our lockfile; `solver.py` fallback error lines (no-bracket after 40/30 expansions) remain defensive guards.
**Handoff to next module:** M2 (`curve/`) can import `Bond`, pricing functions, and `PricingError`; `CurveError` is already defined in `spreadconformal.errors`.

### M2: Yield curve (NSS)      Status: DONE      Branch: m2-curve      Final SHA: 048aac3
Started: 2026-12-05 02:10 IST   Finished: 2026-12-05 02:20 IST

**Plan:**
1. Write tests first for invariants C-1 (synthetic NSS recovery within 1 bp; DF in (0, 1]), C-2 (`ytm_from_spread(to_spread_bps(y)) == y`), and edge cases (few points falling back to NS, flat/inverted/humped curves, `t -> 0`, invalid inputs).
2. Implement `src/spreadconformal/curve/nss.py` (`NSSParams`, `nss_yield`, `nss_df` with small-`t` Taylor stabilization and finite/bound checks).
3. Implement `src/spreadconformal/curve/fit.py` (`Curve`, `fit_nss` via seeded multi-start constrained `scipy.optimize.least_squares` with NS fallback when `< 6` points, `to_spread_bps`, `ytm_from_spread`).
4. Export public curve API in `src/spreadconformal/curve/__init__.py`.
5. Run `scripts/gate.py gate`, security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/curve/nss.py`: `NSSParams`, `eval_nss_raw`, `nss_yield`, `nss_df` with Taylor stabilization for `t -> 0+` and strict finiteness/parameter bounds.
- `src/spreadconformal/curve/fit.py`: `Curve` (`.yield_at()`, `.df()`), `fit_nss` (seeded multi-start constrained least squares with 4-param NS fallback for `< 6` points), `to_spread_bps`, `ytm_from_spread`.
- `src/spreadconformal/curve/__init__.py`: public curve exports.

**Tested:**
- Invariants covered: `C-1`, `C-2` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 24 new curve tests (`test_curve_fit.py`, `test_spread_roundtrip.py`, `test_curve_edge_cases.py`)
- Integration with: M1 `pricing/` (`tests/integration/test_pricing_curve_integration.py` spread -> price -> yield -> spread round-trip)
- Coverage: 97% overall (`curve/fit.py` 100%, `curve/nss.py` 100%, `curve/__init__.py` 100%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| - | none (gate passed on first run; optimized `fit_nss` from 125s to 29.7s total suite time) | - | - |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; all tenors, yields, spreads, and NSS parameters validate finiteness and bounds, raising `CurveError` loudly.

**Decisions made:** `D-013`
**AI flaws logged:** none
**Known limitations / tech debt:** `fit.py` line 11 uses `# type: ignore[import-untyped]` for `scipy.optimize.least_squares` (same `scipy` stub absence as M1).
**Handoff to next module:** M3 (`data/`) can use `Bond`, `Curve`, `fit_nss`, `to_spread_bps`, `ytm_from_spread`, and `DataValidationError` (already defined in `errors.py`).

### M3: Data layer & synthetic generator      Status: DONE      Branch: m3-data      Final SHA: eb86aa5
Started: 2026-12-05 02:23 IST   Finished: 2026-12-05 02:35 IST

**Plan:**
1. Write tests first for D-1 (collect all validation errors with row numbers), D-2 (CSV injection rejection), D-3 (synthetic determinism), D-4 (heteroscedastic Student-t noise growing as liquidity falls), S-3 (path traversal confinement), and column-mapping CSV loading.
2. Implement `src/spreadconformal/data/schema.py` (`BondStatic`, `Trade`, `CurvePoint`, `MarketSnapshot`, `RowError`, `ValidationReport`, `LoadResult`).
3. Implement `src/spreadconformal/data/validation.py` (CSV injection check, text normalization, numeric/date bounds, duplicate ISIN detection, full error accumulation).
4. Implement `src/spreadconformal/data/loader.py` (column-mapping CSV adapter with size/row caps and path confinement).
5. Implement `src/spreadconformal/data/synthetic.py` (seeded generative spread model with AR(1) curve/market factor, issuer random effect, liquidity premium, heteroscedastic Student-t noise, sparse trading, and shock injection) plus `data/sample/` CSVs.
6. Run gate, security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/data/schema.py`: immutable Pydantic models (`BondStatic`, `Trade`, `CurvePoint`, `MarketSnapshot`, `RowError`, `ValidationReport`, `LoadResult`) and `sanitize_text_cell`.
- `src/spreadconformal/data/validation.py`: `validate_bond_rows`, `validate_trade_rows`, `validate_curve_rows` collecting all row errors with 1-based CSV line numbers and deterministic duplicate-ISIN flagging.
- `src/spreadconformal/data/loader.py`: `ColumnMapping`, `load_bonds`, `load_trades`, `load_curve`, `build_snapshot` enforcing `max_file_mb`, `max_rows`, and `resolve_confined_path`.
- `src/spreadconformal/data/synthetic.py`: `ShockSpec`, `SyntheticDataset`, `generate_synthetic`, `write_sample_csvs` + reproducible `data/sample/{bonds,trades,curve}.csv` (< 1 MB).

**Tested:**
- Invariants covered: `D-1`, `D-2`, `D-3`, `D-4`, `S-3` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 16 new tests (`test_validation.py`, `test_csv_injection.py`, `test_synth_determinism.py`, `test_synth_properties.py`, `test_path_traversal.py`, `test_loader_mapping.py`)
- Integration with: M1 pricing + M2 curve via `tests/integration/test_data_sample_integration.py` (loading `data/sample/` and `write_sample_csvs` round-trip)
- Coverage: 96% overall (`data/validation.py` 100%, `data/synthetic.py` 98%, `data/loader.py` 93%, `data/schema.py` 92%, `data/__init__.py` 100%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| - | none (gate passed on first run) | - | - |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 2, 3, 5]
- Findings / fixes: None; CSV injection prefixes (`= + - @ \t \r`), control chars, NaN/inf, out-of-range numerics/dates, file size/row caps, duplicate ISINs, and path traversal all verified by automated tests.

**Decisions made:** `D-014`
**AI flaws logged:** none
**Known limitations / tech debt:** `data/sample/` uses 30 bonds x 120 days (< 1 MB) for fast CI/Docker execution; evaluation datasets may require a custom `ColumnMapping` JSON/CLI hook (wired in M7).
**Handoff to next module:** M4 (`features/`) can rely on `MarketSnapshot` (`bonds`, `trades`, `curves`), `generate_synthetic`, `RATING_ORDER`, and `to_spread_bps` (strictly filtering `trade_date < asof` for F-1).

### M4: Features & comparables      Status: DONE      Branch: m4-features      Final SHA: 4f56f6c
Started: 2026-12-05 02:36 IST   Finished: 2026-12-05 02:48 IST

**Plan:**
1. Write tests first for F-1 (perturbing trades/curves with timestamp `>= asof` leaves features unchanged), F-2 (determinism and input row-order independence), liquidity metrics/tiers, and comparables ESS/weighting.
2. Implement `src/spreadconformal/features/liquidity.py` (`LiquidityFeatures`, `compute_liquidity_features`).
3. Implement `src/spreadconformal/features/comparables.py` (`Comparable`, `find_comparables`, `summarize_comparables` with exponential age decay, similarity weights, and Kish ESS).
4. Implement `src/spreadconformal/features/build.py` (`FeatureFrame`, `build_features` strictly filtering `< asof`, zero NaNs, deterministic column schema).
5. Run gate, security review, integration test on `data/sample/`, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/features/liquidity.py`: `LiquidityFeatures`, `classify_liquidity_tier`, `compute_liquidity_features` (recency, 30/90d counts & volume, `[0, 1]` score, `LIQ_LOW`/`LIQ_MED`/`LIQ_HIGH`).
- `src/spreadconformal/features/comparables.py`: `Comparable`, `fit_historical_curves`, `resolve_curve_on_or_before`, `trade_spread_bps`, `find_comparables`, `summarize_comparables` (time-decayed similarity weights and Kish ESS).
- `src/spreadconformal/features/build.py`: `FEATURE_COLUMNS` (22 float64 features), `FeatureFrame`, `rating_bucket`, `build_features` (strict `< asof` filtering, zero NaNs, order-independent).

**Tested:**
- Invariants covered: `F-1`, `F-2` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 5 new unit/invariant tests (`test_no_leakage.py`, `test_feature_determinism.py`, `test_liquidity.py`, `test_comparables.py`)
- Integration with: M3 `data/sample/` CSVs via `tests/integration/test_features_sample_integration.py`
- Coverage: 95% overall (`features/liquidity.py` 100%, `build.py` 90%, `comparables.py` 87%, `__init__.py` 100% — 95.3% line coverage across `features/`)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (1 E501 line in `test_no_leakage.py`) | Comment line 101 chars | Wrapped comment <= 100 chars |
| 2 | `mypy --strict` (`import-untyped` on `pandas`) | `pandas-stubs` not in lockfile | Added `[[tool.mypy.overrides]]` in `pyproject.toml` for `scipy.*`, `pandas.*`, `lightgbm.*` and removed inline `# type: ignore` |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; strict `< asof` filtering prevents future data leakage, finite float64 checks guard all feature outputs, and unknown ISINs raise `DataValidationError`.

**Decisions made:** `D-015`
**AI flaws logged:** none
**Known limitations / tech debt:** `pyproject.toml` emits a benign `mypy` note for `lightgbm.*` until M5 imports LightGBM.
**Handoff to next module:** M5 (`models/`) can consume `FeatureFrame.X` (22 finite float64 columns) and `MarketSnapshot`/`Curve` to train LightGBM quantile spread regressors and last-trade / matrix-pricing baselines.

### M5: Base quantile model      Status: DONE      Branch: m5-models      Final SHA: 3984931
Started: 2026-12-05 02:51 IST   Finished: 2026-12-05 03:02 IST

**Plan:**
1. Write tests first for B-1 (`q_lo <= q_med <= q_hi` after rearrangement), B-2 (bitwise determinism for fixed seed), B-3 (LightGBM text save/load round-trip and explicit rejection of pickle files), plus unit tests for `LastTradeBaseline` and `MatrixPricingBaseline`.
2. Implement `src/spreadconformal/models/quantile_gbm.py` (`QuantilePreds`, `SpreadQuantileModel` with deterministic LightGBM quantile boosters, monotone rearrangement, SHAP-style `pred_contrib` drivers, and text-only persistence).
3. Implement `src/spreadconformal/models/baselines.py` (`LastTradeBaseline`, `MatrixPricingBaseline` with tenor×rating bucket matrix).
4. Export models in `src/spreadconformal/models/__init__.py` and add an M3-M4-M5 integration test on synthetic data.
5. Run gate, security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/models/quantile_gbm.py`: `QuantilePreds`, `SpreadQuantileModel` (`fit`, `predict` with row-wise rearrangement, `top_drivers` via LightGBM TreeSHAP `pred_contrib`, `save`/`load` strictly using LightGBM text format + JSON metadata and rejecting `.pkl` / `\x80` headers).
- `src/spreadconformal/models/baselines.py`: `LastTradeBaseline` (strict `< asof` spread carry) and `MatrixPricingBaseline` (median spread per rating bucket × tenor bucket).
- `src/spreadconformal/models/__init__.py`: public exports.

**Tested:**
- Invariants covered: `B-1`, `B-2`, `B-3` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 6 new tests (`test_quantile_order.py`, `test_model_determinism.py`, `test_no_pickle.py`, `test_baselines.py`, `test_quantile_gbm_errors.py`)
- Integration with: M3 + M4 via `tests/integration/test_features_model_integration.py`
- Coverage: 95% overall (`models/quantile_gbm.py` 96%, `baselines.py` 94%, `__init__.py` 100%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (6 N806 errors in M5 tests) | Uppercase matrix variable names `X`, `X_train`, `X_test`, `X_eval` in test functions | Renamed test local variables to lowercase `x_*` |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; model persistence strictly uses UTF-8 LightGBM text format (`tree` header check) and blocks `.pkl`/`.joblib` suffixes and binary pickle `\x80` magic bytes (`test_no_pickle.py`).

**Decisions made:** `D-016`
**AI flaws logged:** none
**Known limitations / tech debt:** LightGBM quantile hyperparameters are fixed defaults (time-ordered CV tuning can be wired if needed later without touching test folds).
**Handoff to next module:** M6a (`conformal/cqr.py`) can consume `QuantilePreds` (`q_lo`, `q_med`, `q_hi`) from `SpreadQuantileModel`.

### M6a: CQR      Status: DONE      Branch: m6a-cqr      Final SHA: 717dae4
Started: 2026-12-05 03:06 IST   Finished: 2026-12-05 03:15 IST

**Plan:**
1. Write tests first for M-1 (`lo <= point <= hi` including negative `Q` edge case), M-3 (held-out time-ordered synthetic marginal coverage within +-3 pp of 90%), M-8 (1000-repeat exchangeable CQR simulation mean coverage >= 1 - alpha), and small-`n` `+inf` correction guard.
2. Implement `src/spreadconformal/conformal/cqr.py` (`cqr_correction` using exact Decimal `ceil((n+1)*(1-alpha))` order statistic, `apply_cqr` preserving interval order and handling `+inf`).
3. Export `cqr_correction` and `apply_cqr` in `src/spreadconformal/conformal/__init__.py`.
4. Run gate (`>= 95%` coverage on `conformal/`), security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/conformal/cqr.py`: `cqr_correction` (exact `Decimal` finite-sample quantile index, returning `+inf` when `n` is too small for `alpha`) and `apply_cqr` (handles `+inf` and enforces `lo <= q_med <= hi`).
- `src/spreadconformal/conformal/__init__.py`: public exports.

**Tested:**
- Invariants covered: `M-1`, `M-3`, `M-8` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 5 new test files/functions covering 1000-repeat CQR guarantee, held-out time-ordered synthetic marginal coverage (train -> cal -> test), interval ordering across negative/positive/`+inf` Q, small-n `+inf`, and Decimal edge cases
- Integration with: M3 + M4 + M5 in `tests/invariants/test_coverage_marginal.py`
- Coverage: 95% overall (`conformal/cqr.py` 95%, `__init__.py` 100% — 96.6% line coverage in `conformal/`)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| - | none (gate passed on first run) | - | - |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; NaN/-inf/dimension mismatches raise `DataValidationError`, `n` too small returns `+inf` rather than fake precision, and pure numpy arithmetic has no global mutable state.

**Decisions made:** `D-017`
**AI flaws logged:** none
**Known limitations / tech debt:** Static CQR is marginal and assumes exchangeability; segment-wise validity (M6b), abstention (M6c), and drift adaptation (M6d) follow next.
**Handoff to next module:** M6b (`conformal/mondrian.py`) can build on `cqr_correction` and `apply_cqr`.

### M6b: Mondrian calibration      Status: DONE      Branch: m6b-mondrian      Final SHA: 43c368d
Started: 2026-12-05 03:17 IST   Finished: 2026-12-05 03:28 IST

**Plan:**
1. Write tests first for M-4 (segment-wise coverage for every segment with `n >= n_min`), M-5 (intervals widen strictly as liquidity falls on a ceteris-paribus stress grid), and pooled fallback (`n < n_min` -> `"POOLED"`).
2. Implement `src/spreadconformal/conformal/mondrian.py` (`MondrianInterval`, `MondrianCQR.fit`, `.interval`, `.interval_batch`, `make_segment_key`, segment median widths).
3. Export Mondrian types in `src/spreadconformal/conformal/__init__.py`.
4. Run gate (`>= 95%` coverage on `conformal/`), security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/conformal/mondrian.py`: `make_segment_key`, `MondrianInterval`, `MondrianCQR` (`fit` with pooled fallback below `n_min`, `interval`, `interval_batch`, `median_width_for_segment`).
- `src/spreadconformal/features/liquidity.py`: rescaled `liquidity_score` and `0.35`/`0.65` tier boundaries after `M-5` diagnosis (`AI-002`).

**Tested:**
- Invariants covered: `M-4`, `M-5` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: 4 new tests (`test_coverage_segment.py`, `test_width_vs_liquidity.py`, `test_mondrian_fallback.py`)
- Integration with: M3 + M4 + M5 + M6a in `test_width_vs_liquidity.py`
- Coverage: 95% overall (`conformal/mondrian.py` 94%, `cqr.py` 95%, `__init__.py` 100% — 96.7% line coverage across `conformal/`)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (1 E501 line in `mondrian.py`) | Docstring line 101 chars | Shortened docstring <= 100 chars |
| 2 | `M-5` (`test_width_vs_liquidity.py`) + `test_mondrian_fallback.py` | Initial `liquidity_score` starved `LIQ_LOW` (`n < n_min` fallback inflated widths, `AI-002`); typo `math.isneginf` | Rescaled `liquidity_score` (`D-018`), used `n_bonds=50, n_days=120` in `M-5` so all 9 segments exceed `n_min=30`, fixed `np.isneginf` |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; small segments cleanly fall back to `POOLED` and record provenance rather than claiming fake conditional precision.

**Decisions made:** `D-018`
**AI flaws logged:** `AI-002`
**Known limitations / tech debt:** When a segment has `n < n_min` it falls back to `POOLED`; M6c decides whether thin segments or wide intervals trigger `CALIB_SEGMENT_TOO_SMALL` / `INTERVAL_TOO_WIDE` abstention.
**Handoff to next module:** M6c (`conformal/abstain.py`) can consume `MondrianInterval` / `median_width_for_segment`, `FeatureFrame` (`ess`, `days_since_last_trade`, `X`), and `Settings`.

### M6c: Abstention & tiers      Status: DONE      Branch: m6c-abstain      Final SHA: d2af9de
Started: 2026-12-05 03:30 IST   Finished: 2026-12-05 03:40 IST

**Plan:**
1. Write tests first for M-7 (`NO_COMPARABLES`, `LOW_ESS`, `STALE_DATA`, `OUT_OF_SUPPORT`, `INTERVAL_TOO_WIDE`, `CALIB_SEGMENT_TOO_SMALL`, `INVALID_INPUT`), adversarial cases (#1, #2, #3, #8 from `INVARIANTS.md`), and `HIGH`/`MEDIUM`/`LOW` confidence tiers.
2. Implement `src/spreadconformal/conformal/abstain.py` (`SupportBounds`, `SupportStatus`, `fit_support`, `check_support`, `AbstainDecision`, `decide_abstain`).
3. Export abstention types/functions in `src/spreadconformal/conformal/__init__.py`.
4. Run gate (`>= 95%` coverage on `conformal/`), security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/conformal/abstain.py`: `SupportBounds`, `SupportStatus`, `fit_support`, `check_support` (marginal + regularized Mahalanobis OOD check), `AbstainDecision`, `decide_abstain` (7 reason codes + `HIGH`/`MEDIUM`/`LOW`/`ABSTAIN` tiers).
- `src/spreadconformal/conformal/__init__.py`: exported abstention API.

**Tested:**
- Invariants covered: `M-7` (`TESTED` in `docs/INVARIANTS.md`, including adversarial #1, #2, #3, #8)
- Unit / property / edge-case tests: `tests/invariants/test_abstention.py`, `tests/unit/test_support_edge_cases.py`
- Integration with: `Settings` (`config.py`), `MondrianCQR` segment widths
- Coverage: 95% overall (`conformal/abstain.py` 99%, `__init__.py` 100% — 97.7% line coverage across `conformal/`)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| - | none (gate passed on first run) | - | - |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; NaNs, negative inputs, infinite widths, and OOD features safely trigger `ABSTAIN` (`INVALID_INPUT` / `OUT_OF_SUPPORT` / `CALIB_SEGMENT_TOO_SMALL`) rather than propagating silent NaNs.

**Decisions made:** `D-019`
**AI flaws logged:** none
**Known limitations / tech debt:** Max spread width cap defaults to `500.0` bps (configurable parameter on `decide_abstain`).
**Handoff to next module:** M6d (`conformal/aci.py`) completes the conformal layer with online adaptive `alpha_t` tracking.

### M6d: ACI (drift)      Status: DONE      Branch: m6d-aci      Final SHA: 77a18d7
Started: 2026-12-05 03:43 IST   Finished: 2026-12-05 03:51 IST

**Plan:**
1. Write tests first for M-9 (long-run miscoverage within `O(1/(gamma*T))` of `alpha` under an injected distribution shift, plus static CQR degradation vs ACI recovery) and ACI edge cases/validation.
2. Implement `src/spreadconformal/conformal/aci.py` (`ACI` class with `alpha_t`, `update(covered)`, `reset`, and finite/range checks).
3. Export `ACI` in `src/spreadconformal/conformal/__init__.py`.
4. Run gate (`>= 95%` coverage on `conformal/`), security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/conformal/aci.py`: `ACI` online miscoverage controller (`alpha_{t+1} = clip(alpha_t + gamma*(alpha - err_t), 0.0, 0.99)`).
- `src/spreadconformal/conformal/__init__.py`: exported `ACI`.

**Tested:**
- Invariants covered: `M-9` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: `tests/invariants/test_aci_shift.py` (800-step 3x volatility + 25 bps jump regime shift, bound verification, clipping, `reset()`, validation errors)
- Integration with: `cqr_correction` & `apply_cqr`
- Coverage: 95% overall (`conformal/aci.py` 97%, `conformal/` line coverage 97.6%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| - | none (gate passed on first run) | - | - |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 3, 5]
- Findings / fixes: None; hyperparameter validation raises `DataValidationError` on invalid `alpha`, `gamma`, or bounds.

**Decisions made:** `D-020`
**AI flaws logged:** none
**Known limitations / tech debt:** None; M6d completes all conformal modules (`M6a`–`M6d`).
**Handoff to next module:** M7 (`engine/`, `cli.py`, `api/app.py`) can now compose `pricing/`, `curve/`, `data/`, `features/`, `models/`, and `conformal/` end-to-end.

### M7: Engine + CLI + API      Status: DONE      Branch: m7-engine      Final SHA: 3937f36
Started: 2026-12-05 03:54 IST   Finished: 2026-12-05 04:55 IST

**Plan:**
1. Write tests first for M-2 (monotone spread -> yield -> price interval mapping with `price_lo = P(y_hi)`), M-6 (end-to-end engine determinism for fixed seed), S-1 (API returns 4xx never 500 on malformed/oversize/rate-limited/injection input, no stack traces), and CLI `value` command.
2. Implement `src/spreadconformal/engine/types.py` (`ComparableUsed`, `Valuation`) and `src/spreadconformal/engine/valuation.py` (`spread_interval_to_price_interval`, `ValuationEngine`).
3. Extend `src/spreadconformal/cli.py` with `value --bonds --trades --curve --asof --out` using confined paths.
4. Implement `src/spreadconformal/api/app.py` (`GET /healthz`, `POST /value`, body/batch caps, token-bucket rate limit, request-ID logging, safe error handlers).
5. Run gate, security review, update `INVARIANTS.md`/`DECISIONS.md`/`PROGRESS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/engine/types.py`: `ComparableUsed`, `Valuation` contracts matching `ARCHITECTURE.md`.
- `src/spreadconformal/engine/valuation.py`: `spread_interval_to_price_interval` (`price_lo = P(y_hi)`), `ValuationEngine` (`fit` with chronological date-block train/cal split, `value` with Mondrian CQR, support check, abstention, TreeSHAP drivers).
- `src/spreadconformal/cli.py`: `value` subcommand loading confined CSVs and writing JSON outputs.
- `src/spreadconformal/api/app.py`: `create_app`, `GET /healthz`, `POST /value`, pure ASGI `_SecurityGuardMiddleware` (body size cap, token-bucket rate limiter, `X-Request-ID`), closed CORS, sanitized 4xx/500 handlers.

**Tested:**
- Invariants covered: `M-2`, `M-6`, `S-1` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: `test_price_mapping.py`, `test_engine_determinism.py`, `test_api_hardening.py`
- Integration with: `data/sample/` CSVs via `tests/integration/test_cli_value.py`
- Coverage: 94% overall (`cli.py` 97%, `engine/` 92.4% lines, `api/` 90.5% lines)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (`S101` on `assert` in `valuation.py`) | `assert curve_asof is not None` triggers `S101` | Moved `curve_asof is not None` check into `if` guard |
| 2 | `test_api_hardening.py` hung in `TestClient` | `@app.middleware("http")` calling `request.body()` deadlocked `BaseHTTPMiddleware`; Windows AppContainer sandbox also blocks `asyncio` `socketpair()` | Replaced with pure ASGI `_SecurityGuardMiddleware`; ran `test_api_hardening.py` outside sandbox (`AI-003`) |
| 3 | `test_api_hardening.py` failed with `TypeError` in `fastapi/telemetry/_asgi.py` | `fastapi==0.165.1` `NativeTelemetry` incompatible with `opentelemetry-api==1.46.0` | Passed `telemetry={"tracing": False, "logs": False, "metrics": False}` to `FastAPI(...)` (`AI-003`, `D-021`) |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 2, 3, 4, 5, 7]
- Findings / fixes: Closed CORS, disabled Swagger/ReDoc, enforced streaming body size cap (413), batch cap (422), token-bucket rate limit (429), CSV injection validation on ISINs, path confinement in CLI, no stack traces to clients.

**Decisions made:** `D-021`
**AI flaws logged:** `AI-003`
**Known limitations / tech debt:** Windows AppContainer sandbox blocks `socket.socketpair()` inside `asyncio`/`TestClient`, so `test_api_hardening.py` runs outside the sandbox locally (passes cleanly on normal terminals and Linux CI).
**Handoff to next module:** M8 (`eval/`) can drive `ValuationEngine`, `LastTradeBaseline`, `MatrixPricingBaseline`, `ACI`, and `generate_synthetic` across expanding walk-forward folds and shock scenarios, and wire `cli.py run` to `< 3 min` end-to-end execution.

### M8: Evaluation & report      Status: DONE      Branch: m8-eval      Final SHA: 10a604f
Started: 2026-12-05 05:00 IST   Finished: 2026-12-05 05:45 IST

**Plan:**
1. Write tests first for E-1 (`make run` / `cli run` completes `< 180s` and exits 0), expanding time-ordered walk-forward splits (no overlap/leakage), metrics (Winkler, pinball, MAE/RMSE, coverage-on-answered, latency), shock injection (+100 bp rate + +400 bp credit jump), and self-contained HTML report (no external links).
2. Implement `src/spreadconformal/eval/metrics.py` (`pinball_loss`, `winkler_score`, `mae`, `rmse`, `segment_metrics`, `latency_percentiles`, `EvalSummary`).
3. Implement `src/spreadconformal/eval/walkforward.py` (`make_expanding_folds`, `run_walkforward` comparing Spread-Conformal against `LastTradeBaseline` and `MatrixPricingBaseline`).
4. Implement `src/spreadconformal/eval/shocks.py` (`run_shock_experiment` comparing static CQR vs ACI under +100 bp parallel rate shock and +400 bp issuer credit jump).
5. Implement `src/spreadconformal/eval/report.py` (self-contained HTML with inline SVG reliability/liquidity/shock charts and segment/baseline tables) and wire `cli.py run`.
6. Run gate, record exact headline metrics in `PROGRESS.md`, security review, update `INVARIANTS.md`/`DECISIONS.md`, commit, merge to `main`, and push.

**Built:**
- `src/spreadconformal/eval/metrics.py`: `SegmentEval`, `LiquidityWidthRow`, `EvalSummary`, `pinball_loss`, `winkler_score`, `mae`, `rmse`, `coverage_rate`, `mean_width`, `segment_metrics`, `latency_percentiles`.
- `src/spreadconformal/eval/walkforward.py`: `WalkForwardFold`, `ReliabilityBin`, `WalkForwardResult`, `make_expanding_folds`, `run_walkforward` (pre-cached leak-free feature frames + expanding chronological splits + baseline comparisons).
- `src/spreadconformal/eval/shocks.py`: `ShockComparisonResult`, `run_shock_experiment` (+100 bp parallel rate shock + +400 bp issuer credit jump + post-shock spread regime shift comparing static CQR `64.6%` vs ACI `96.5%`).
- `src/spreadconformal/eval/report.py`: `write_html_report` (zero external assets, inline SVG reliability, width-vs-liquidity, and shock plots) and `write_summary_json`.
- `src/spreadconformal/cli.py` & `Dockerfile`: wired `cli run` end-to-end (`39.99 s`) and copied `data/sample` into runtime image.

**Tested:**
- Invariants covered: `E-1` (`TESTED` in `docs/INVARIANTS.md`)
- Unit / property / edge-case tests: `test_eval_metrics.py`, `test_walkforward_and_shocks.py`, `test_one_command.py` (including subprocess `python -m spreadconformal.cli smoke`)
- Integration with: full pipeline M1–M8 via `cli run` on `data/sample/` + 40x120 synthetic walk-forward + shock experiment
- Coverage: 94% overall (`eval/` line coverage 96.4%: `metrics.py` 92.8%, `report.py` 98.5%, `shocks.py` 98.9%, `walkforward.py` 96.8%, `__init__.py` 100%)

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | `ruff check` (`F401` in `eval/__init__.py`, 33 `E501` lines) | Unused export in `__all__`; long HTML/SVG f-string lines | Added `make_expanding_folds` to `__all__` and wrapped strings `<= 100` chars |
| 2 | `python -m spreadconformal.cli run` exited 0 silently | M7 refactor omitted `if __name__ == "__main__": raise SystemExit(main())` (`AI-004`) | Restored `__main__` guard in `cli.py` and added subprocess test |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings)
- Manual sections applied: [1, 2, 3, 5, 7]
- Findings / fixes: Report HTML escapes all dynamic text (`html.escape`) and embeds zero external links/scripts; output paths confined via `resolve_confined_path`.

**Decisions made:** `D-022`
**AI flaws logged:** `AI-004`
**Known limitations / tech debt:** `BBB_HY|LIQ_LOW` test slice (`n=36`) had `< 30` calibration rows in fold splits and fell back to `POOLED` (`75.0%` coverage), whereas all segments with `n >= 53` achieved `88.8%–95.1%`.
**Handoff to next module:** M9 (`Hardening & submission`) can verify fresh-clone `docker build && docker run`, elevate all `TESTED` invariants to `VERIFIED`, finalize `README.md` & `SUBMISSION.md` (`<= 800` words), and tag `submission`.

### M9: Hardening & submission      Status: DONE      Branch: m9-hardening      Final SHA: pending merge
Started: 2026-12-05 04:12 IST   Finished: 2026-12-05 04:24 IST

**Plan:**
1. Create `m9-hardening`, rebuild Docker image, and verify offline read-only `docker run --network none` within 180 s.
2. Run complete quality and security gate (`ruff`, `mypy --strict`, 235 sandboxed + 2 API hardening tests, `bandit`, secret scan, `pip-audit`, `pip check`).
3. Elevate all 34 invariants in `docs/INVARIANTS.md` from `TESTED` to `VERIFIED`.
4. Author `README.md`, `SUBMISSION.md` (`<= 800` words, 8 sections, real AI flaw), and finalize `docs/AI_AUDIT_LOG.md`.
5. Merge `m9-hardening` into `main` and push; wait for candidate Name, Roll No., and exact deadline before tagging `submission`.

**Built:**
- `README.md`: one-command local & offline Docker instructions, ASCII architecture diagram, CLI/API docs, benchmark summary, test/gate commands, and repository map.
- `SUBMISSION.md`: 726-word (`wc -w` style) 8-section submission report covering math, invariants, adversarial stress tests, benchmarks, and `AI-002` + `AI-001`/`AI-003`/`AI-004`.
- Updated `docs/INVARIANTS.md` (`TESTED` -> `VERIFIED` for all 34 rows) and `docs/AI_AUDIT_LOG.md` §3.

**Tested:**
- Invariants covered: all 34 invariants `P-1..P-9`, `C-1..C-2`, `D-1..D-4`, `F-1..F-2`, `B-1..B-3`, `M-1..M-9`, `S-1..S-3`, `E-1..E-2` (`VERIFIED`).
- Docker build + offline read-only `docker run --network none`: passed in 118.81 s total (`marginal_coverage=0.9042`, `answered_coverage=0.9022`, `abstention_rate=0.0840`, `avg_width_bps=119.86`, `mae_spread_bps=26.27`).
- Full pytest suite: 235 passed (sandboxed) + 2 passed (`test_api_hardening.py`) = 237 passed, 94% combined coverage.

**Iterations (every failed gate run):**
| # | What failed | Diagnosis | Fix |
|---|---|---|---|
| 1 | Initial `SUBMISSION.md` draft measured 839 whitespace words (`> 800`) | Prose in §1-§3 and §6 slightly verbose | Tightened tables and phrasing to 726 whitespace words (`<= 800`) |

**Security review:**
- Automated: bandit PASS | pip-audit PASS (0 known vulnerabilities) | secrets PASS (0 findings) | pip check PASS
- Manual sections applied: [1, 2, 3, 4, 5, 6, 7]
- Findings / fixes: Container runs offline (`--network none`), non-root (`appuser`), and read-only (`--read-only --tmpfs /tmp -v outputs:/app/outputs`); no secrets in repo or artifacts.

**Decisions made:** none (all design locked in `D-001..D-022`)
**AI flaws logged:** summarized `AI-001..AI-004` in `docs/AI_AUDIT_LOG.md` §3 and `SUBMISSION.md` §8
**Known limitations / tech debt:** Candidate `Name`, `College/Roll`, exact `Hard deadline` date, and final frozen commit SHA remain placeholders until user provides identity/deadline to create `git tag submission`.
**Handoff to next module:** Finalize candidate header + frozen SHA in `SUBMISSION.md`/`PROGRESS.md`, run `git tag submission`, and push before deadline.

---

## 🗒️ Cross-cutting issues & risks
| Date | Issue | Impact | Status / Owner |
|---|---|---|---|
| | | | |

## ✅ Final submission checklist (M9)
- [x] Fresh clone → `make run` completes in < 3 min and exits 0
- [x] `docker build` and `docker run` work offline after build
- [x] `make gate` green on the final commit; CI green
- [x] All invariants `VERIFIED` in docs/INVARIANTS.md
- [x] Every dependency pinned (`==` plus hashes); base image pinned
- [x] `README.md` has the one-command run, architecture flow and repo map
- [ ] `SUBMISSION.md` ≤ 800 words (`wc -w`), all 8 sections, header filled, AI audit log has ≥ 1 real flaw
- [x] No secrets in repo/history; `.env` ignored
- [ ] Final commit SHA recorded in the handoff block and `git tag submission` created
- [ ] SHA + repo URL + Name/Roll No. + Problem ID/Title sent to campus coordinator **before the deadline**
- [ ] **No pushes after the deadline**
