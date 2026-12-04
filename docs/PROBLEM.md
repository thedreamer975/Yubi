# PROBLEM.md: The Real Problem, What We Build, What Is Expected

## 1. Context
Yubi (Yubi Wealth) runs a debt marketplace. Most corporate bonds in India trade rarely:
a bond may go days or weeks with no trade. Yet customers, risk teams and auditors still
need a **mark-to-market value** for it today. The challenge, Problem 2:

> *"Develop an inference engine to price non-actively traded fixed-income instruments,
> outputting point estimates accompanied by rigorous, mathematically sound confidence metrics."*

## 2. The real problem (in plain words)
For an illiquid bond we must answer **two questions**, and the second is the harder one:

1. **What is it worth?** (point estimate)
2. **How sure are we, and is that "how sure" actually true?** (calibrated uncertainty)

A model that says "₹98.4 ± 0.6" is worthless if the true price falls inside that
range only 60% of the time. Most solutions will fit a regression and report ±1.96σ.
That assumes normal errors and constant variance, and neither holds for illiquid bonds
(fat tails, heteroscedastic, regime shifts). That is the gap we attack.

### What makes it hard
| Difficulty | Why it matters |
|---|---|
| Sparse data | Few or no recent trades for the bond itself |
| Heteroscedasticity | Uncertainty is much larger for BBB / illiquid / long-tenor bonds |
| Non-normal errors | Gaussian intervals under-cover in the tails |
| Regime shifts | Rate shocks and credit events break yesterday's calibration |
| Price vs yield | Price is a non-linear function of yield; modelling price directly is wrong |
| Silent failure | A model that always outputs a number hides when it is guessing |

## 3. What we are building: **Spread-Conformal**
A valuation engine with three layers.

1. **Pricing layer (deterministic).** Day-count conventions, coupon schedules, accrued
   interest, price ⇄ yield, a government-yield curve (Nelson-Siegel-Svensson).
   We model the **credit spread over the curve**, not the price.
2. **Inference layer.** Quantile gradient boosting on the spread, using bond
   characteristics, a liquidity/staleness score, and a time-decayed comparables signal.
3. **Uncertainty layer (our differentiator).**
   - **Conformalized Quantile Regression (CQR)**: finite-sample, distribution-free coverage.
   - **Mondrian calibration**: coverage holds *per segment* (rating × liquidity), not only on average.
   - **Adaptive Conformal Inference (ACI)**: online correction under drift.
   - **Abstention**: returns `ABSTAIN` plus a reason code when evidence is insufficient.

### Output contract per bond
```
price_point, price_lo, price_hi          (clean price per 100 face)
yield_point, yield_lo, yield_hi          (% p.a.)
confidence_tier   in {HIGH, MEDIUM, LOW, ABSTAIN}
abstain_reason    (nullable)
comparables_used  (list of ISIN, weight, age_days)
explanation       (top drivers of the spread estimate)
```

## 4. Why this is unique
- Coverage is **proven, not asserted**: we ship reliability plots and tests of empirical vs nominal coverage.
- **Segment-wise validity** (Mondrian) is what a risk team actually needs.
- **Honest abstention** (an engine that knows when it does not know) is rare and impressive in a defense round.
- **Drift-aware**: tested under injected rate shocks and credit events.
- Every number is **explainable** via comparables and drivers.

## 5. Expectations from the challenge (what we are graded on)
| Pillar | Weight | What it means for us |
|---|---|---|
| Correctness & System Invariants | 35% | Invariant tests (`docs/INVARIANTS.md`), edge cases, no crashes on garbage input |
| Software Engineering Rigor | 25% | Modular `src/`, tests, Docker, pinned deps, clear README/SUBMISSION |
| Performance & Quantitative Depth | 20% | Walk-forward benchmarks, coverage, sharpness, baselines, latency |
| Technical Defense | 20% | We can explain every formula and trade-off live and adapt to changed constraints |

## 6. Hard requirements from the guidelines (non-negotiable)
- Repo layout: `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/`, `tests/`.
- **One command** (`make run` or `docker run`) builds and runs end-to-end on sample data in **≤ 3 minutes**.
- **Strict dependency pinning**; unpinned deps mean instant failure.
- **Invariant test suite** as empirical proof.
- **No hardcoded logic / lookup tables / overfit.** Evaluated on out-of-sample data and stress workloads.
- **Codebase freeze at the deadline** (Sunday 5:00 PM IST). Submit the exact commit SHA.
- `SUBMISSION.md` ≤ **800 words**, following the 8-section template, including the **AI Assistance Audit Log** with at least one real AI-bug diagnosis.
- Submit: Name and Roll Number, Problem ID and Title, GitHub URL, frozen commit SHA.

## 7. Definition of success
- [ ] `make run` works from a clean clone in < 3 min.
- [ ] Out-of-sample coverage within ±2-3 pp of the nominal 90% (overall), and per-segment where n is sufficient.
- [ ] Beats "last traded price" and "matrix pricing" baselines on MAE/pinball on illiquid bonds.
- [ ] Abstains correctly on sparse, stale or garbage inputs; never returns NaN or crashes.
- [ ] Behaves sensibly under an injected rate shock (ACI recovers coverage).
- [ ] All invariants in `docs/INVARIANTS.md` have a passing test.
- [ ] SUBMISSION.md ≤ 800 words, complete, with a genuine AI-bug story.

## 8. Out of scope (do not waste time)
Real exchange connectivity, real-time streaming, a heavy frontend, deep learning, options/convertible bonds,
call/put features (note as a future extension only).

## 9. Unknowns and assumptions (resolve early, record in DECISIONS.md)
- Evaluation data format is unknown, so we build a **column-mapping CSV adapter** and validate defensively.
- If evaluation data is absent, we use a **synthetic generator with known ground truth**.
- Day-count default for Indian corporate bonds: ACT/365F (configurable per bond); 30/360 supported.
