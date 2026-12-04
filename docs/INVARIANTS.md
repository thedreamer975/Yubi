# INVARIANTS.md: What Must Always Be True, and the Test That Proves It

Scoring weights Correctness and Invariants at **35%**. Each row is a promise we can demonstrate.
**Status values:** `TODO` → `TESTED` (test passes) → `VERIFIED` (passes in the integrated system and in the final Docker run).
The agent updates the Status column when a module finishes.

## Pricing (M1)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| P-1 | `yield_from_price(clean_price(y)) == y` within 1e-8 across a grid of coupons, tenors, frequencies, conventions (property-based) | `tests/invariants/test_pricing_roundtrip.py` | VERIFIED |
| P-2 | Price strictly decreasing in yield | `tests/invariants/test_pricing_monotone.py` | VERIFIED |
| P-3 | Pull-to-par: as settle → maturity, clean price → 100 (ex final coupon) | `tests/invariants/test_pull_to_par.py` | VERIFIED |
| P-4 | Zero-coupon price equals the closed-form `100·(1+y/f)^(−f·τ)` | `tests/unit/test_zero_coupon.py` | VERIFIED |
| P-5 | A bond with coupon == yield on a coupon date prices at par (100) | `tests/invariants/test_par_bond.py` | VERIFIED |
| P-6 | `0 ≤ accrued ≤ one coupon`; accrued = 0 on a coupon date; `dirty = clean + accrued` | `tests/unit/test_accrued.py` | VERIFIED |
| P-7 | Day-count reference values (30/360 month-end, Feb-29, ACT/ACT ICMA) match published examples | `tests/unit/test_daycount.py` | VERIFIED |
| P-8 | Schedule dates strictly increasing; last == maturity; sum of cash flows == coupons·n + face | `tests/unit/test_schedule.py` | VERIFIED |
| P-9 | Modified duration ≈ −(1/P)·dP/dy (central finite difference, tol 1e-6); convexity > 0 | `tests/invariants/test_greeks.py` | VERIFIED |

## Curve (M2)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| C-1 | NSS fit recovers a known synthetic curve within 1 bp; discount factors ∈ (0, 1] | `tests/invariants/test_curve_fit.py` | VERIFIED |
| C-2 | `ytm_from_spread(to_spread_bps(y)) == y` (round-trip) | `tests/unit/test_spread_roundtrip.py` | VERIFIED |

## Data (M3)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| D-1 | Loader reports ALL validation errors with row numbers; never crashes on malformed rows (non-strict) | `tests/unit/test_validation.py` | VERIFIED |
| D-2 | CSV injection payloads (`=cmd`, `+`, `-`, `@`) rejected in text fields | `tests/security/test_csv_injection.py` | VERIFIED |
| D-3 | Synthetic generator is bit-for-bit deterministic for a fixed seed | `tests/invariants/test_synth_determinism.py` | VERIFIED |
| D-4 | Synthetic generator's empirical noise is heteroscedastic (variance ↑ as liquidity ↓), which is the point of the data | `tests/unit/test_synth_properties.py` | VERIFIED |

## Features (M4)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| F-1 | **No future leakage**: perturbing any data with timestamp ≥ asof does not change features for asof | `tests/invariants/test_no_leakage.py` | VERIFIED |
| F-2 | Feature build is deterministic and order-independent of input rows | `tests/invariants/test_feature_determinism.py` | VERIFIED |

## Model (M5)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| B-1 | After fix-up, `q_lo ≤ q_med ≤ q_hi` for every row | `tests/invariants/test_quantile_order.py` | VERIFIED |
| B-2 | Same seed and data → identical predictions (bitwise) | `tests/invariants/test_model_determinism.py` | VERIFIED |
| B-3 | Models are saved and loaded via text format; loading rejects pickle files | `tests/security/test_no_pickle.py` | VERIFIED |

## Conformal and engine (M6, M7)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| M-1 | `lo ≤ point ≤ hi` always (price and yield) | `tests/invariants/test_interval_order.py` | VERIFIED |
| M-2 | Spread-interval → price-interval mapping is monotone; `price_lo = P(y_hi)` | `tests/invariants/test_price_mapping.py` | VERIFIED |
| M-3 | **Marginal coverage**: on held-out, time-ordered test data, empirical coverage within ±3 pp of the nominal 90% | `tests/invariants/test_coverage_marginal.py` | VERIFIED |
| M-4 | **Segment coverage**: for every segment with n ≥ n_min, coverage within tolerance of nominal | `tests/invariants/test_coverage_segment.py` | VERIFIED |
| M-5 | **Intervals widen as liquidity falls**, checked on a stress set where only liquidity changes | `tests/invariants/test_width_vs_liquidity.py` | VERIFIED |
| M-6 | Deterministic end-to-end output for a fixed seed | `tests/invariants/test_engine_determinism.py` | VERIFIED |
| M-7 | Abstains (with a reason code) on empty / stale / out-of-support / garbage input; **never NaN, never crashes** | `tests/invariants/test_abstention.py` | VERIFIED |
| M-8 | CQR finite-sample guarantee holds in an exchangeable simulation: mean coverage ≥ 1−α over 1000 repeats | `tests/invariants/test_cqr_guarantee.py` | VERIFIED |
| M-9 | ACI: long-run miscoverage within O(1/(γT)) of α under an injected shift | `tests/invariants/test_aci_shift.py` | VERIFIED |

## Security and operations (cross-cutting)
| ID | Invariant | Test file | Status |
|---|---|---|---|
| S-1 | API returns 4xx (never 500) on malformed input; oversize body/batch rejected; no stack trace in responses | `tests/security/test_api_hardening.py` | VERIFIED |
| S-2 | No `eval`/`exec`/`pickle`/`yaml.load` (unsafe) in `src/` (static check) | `tests/security/test_forbidden_calls.py` | VERIFIED |
| S-3 | Path inputs cannot escape the allowed data directory (traversal rejected) | `tests/security/test_path_traversal.py` | VERIFIED |
| E-1 | `make run` completes < 180 s from a clean clone on the sample data and exits 0 | `tests/integration/test_one_command.py` (+ CI timing) | VERIFIED |
| E-2 | All dependencies pinned (`==`); lockfile hashes verify; Docker build reproducible | `tests/security/test_pinning.py` | VERIFIED |

## Adversarial scenarios to cover explicitly (feeds SUBMISSION §5)
1. Bond with zero comparables and no trades → ABSTAIN `NO_COMPARABLES`.
2. Last trade 400 days old → ABSTAIN `STALE_DATA` or LOW tier with a very wide interval.
3. Feature far outside training range (e.g. 45-year tenor) → `OUT_OF_SUPPORT`.
4. Rate shock (+100 bp parallel) → ACI restores coverage; static CQR visibly degrades (documented).
5. Credit event (one issuer jumps +400 bp) → comparables must not silently propagate stale tight spreads to its peers without a width increase.
6. Malformed rows, duplicate ISINs, maturity < settle, negative prices, NaN/inf, huge numbers, unicode/emoji in names.
7. Out-of-order trade dates; trades dated in the future relative to `asof` (must be ignored, F-1).
8. Tiny calibration set (n too small for α) → infinite correction → abstain, not a fake interval.
