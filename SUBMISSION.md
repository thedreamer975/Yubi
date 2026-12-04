# Spread-Conformal: Uncertainty-Quantified Fixed-Income Valuation

**Candidate:** [Name TBD] · **College / Roll No.:** [Roll No. TBD]  
**Problem:** Problem 2 — Illiquid Fixed-Income Valuation with Distribution-Free Uncertainty  
**Repository:** https://github.com/thedreamer975/Yubi/ · **Frozen Commit SHA:** `[pending submission tag]`

## 1. Problem & Approach

Illiquid corporate bonds trade sporadically, making point-price estimates misleading when evidence is stale or regimes shift. **Spread-Conformal** decomposes valuation into (1) an arbitrage-free Nelson-Siegel-Svensson (NSS) sovereign curve and (2) credit spread over curve modeled via LightGBM quantile regressors wrapped in **Mondrian Conformalized Quantile Regression (CQR)**, with **Adaptive Conformal Inference (ACI)** for drift and an explicit **abstention gate** when evidence is thin. Modeling spread removes rate and pull-to-par non-stationarity while preserving exact coverage under monotone spread-to-price inversion.

## 2. Architecture & Design Decisions

`src/spreadconformal/` isolates `pricing/` (ICMA/30-360 day-counts, schedules, DCF, Brent+Newton solver), `curve/` (NSS fit), `data/` (non-strict CSV validation, path confinement, synthetic generator), `features/` (strictly causal `< asof` liquidity & halflife comparables), `models/` (LightGBM quantiles + baselines), `conformal/` (CQR, Mondrian, abstention, ACI), `engine/`, `api/` (FastAPI `/healthz`, `/value`), and `eval/`.

Key decisions (`docs/DECISIONS.md`):
- **Spread target + monotone price inversion** (`D-001`, `D-021`): prevents accrued-coupon sawtooth and tenor compression from distorting intervals.
- **Zero-pickle persistence** (`D-004`, `B-3`): LightGBM models serialize strictly to text; `pickle`/`eval`/`yaml.load` are banned statically.
- **Causal features** (`D-003`, `F-1`): trades filter strictly `trade_date < asof`.

## 3. Mathematical Formulation

For bond $i$ at date $t$, target spread (bps) is $s_{i,t} = (\text{ytm}_{i,t} - c(\tau_i; \theta_t)) \times 100$. LightGBM estimates $\hat{q}_{\alpha/2}, \hat{q}_{0.5}, \hat{q}_{1-\alpha/2}$ via pinball loss $\rho_\tau(u) = u(\tau - \mathbf{1}[u<0])$ with isotonic ordering. On chronological calibration split $k = (\text{rating\_bucket}, \text{liquidity\_tier})$, CQR computes $E_i = \max(\hat{q}_{\alpha/2}(x_i) - s_i,\, s_i - \hat{q}_{1-\alpha/2}(x_i))$ and $Q_k = \text{Quantile}_{\lceil (n_k+1)(1-\alpha) \rceil / n_k}(E_{i \in k})$ (or `POOLED` if $n_k < n_{\min}$; $+\infty$ if $n$ is tiny), yielding $C(x) = [\hat{q}_{\alpha/2}(x) - Q_k, \hat{q}_{1-\alpha/2}(x) + Q_k]$.

ACI updates $\alpha_{t+1} = \alpha_t + \gamma(\alpha - \text{err}_t)$, bounding miscoverage drift within $O(1/(\gamma T))$. Monotonicity of bond pricing maps yields $y = c(\tau) + s/100$ inversely: $\text{price}_{\text{lo}} = P(y_{\text{hi}})$, $\text{price}_{\text{hi}} = P(y_{\text{lo}})$, transferring coverage exactly to price space.

## 4. Invariants & Correctness Verification

All 34 invariants (`P-1..P-9`, `C-1..C-2`, `D-1..D-4`, `F-1..F-2`, `B-1..B-3`, `M-1..M-9`, `S-1..S-3`, `E-1..E-2`) in `docs/INVARIANTS.md` are **VERIFIED** via Hypothesis property tests, unit/integration suites, and offline Docker execution: yield-price round-trip ($< 10^{-8}$), strict yield monotonicity, finite-difference duration ($< 10^{-6}$), strict non-leakage (`F-1`), 1000-trial exchangeable CQR guarantee (`M-8`), and `4xx`-only hardened API responses (`S-1`).

## 5. Adversarial & Stress Scenarios

All 8 adversarial scenarios (`docs/INVARIANTS.md`) pass: zero comparables abstains (`NO_COMPARABLES`); 400-day stale trades abstain (`STALE_DATA`); 45-year tenors trigger `OUT_OF_SUPPORT`; tiny calibration sets yield $Q = +\infty$ (`INSUFFICIENT_CAL`); malformed CSV/API inputs, formula injection (`=cmd`), `NaN`/`inf`, duplicate ISINs, and future trades reject safely. Under $+100\text{ bp}$ rate shock and $+400\text{ bp}$ issuer jump, static CQR degrades while ACI recovers coverage.

## 6. Quantitative Evaluation & Baselines

3-fold expanding walk-forward (`40` bonds × `120` days, seed `1337`, nominal $90\%$):

| Metric | Spread-Conformal | Last-Trade | Matrix |
|---|---:|---:|---:|
| Marginal / Answered Coverage | **90.42% / 90.22%** | — | — |
| Abstention Rate | **8.40%** | 0% | 0% |
| Spread MAE (bps) / Price MAE | **26.27 / 1.116** | 34.14 / 1.445 | 33.67 / 1.484 |
| Width (`LIQ_HIGH`/`MED`/`LOW`) | **94.60 / 129.26 / 158.01 bps** | — | — |
| Shock (Pre → Static → ACI) | **84.4% → 64.6% → 96.5%** | — | — |

Latency is **1.05 / 1.59 / 1.80 ms** (p50/p95/p99; **901.7 bonds/s**); `make run` takes **39.99 s** ($< 180\text{ s}$). All segments with $n \ge 53$ cover $88.8\%\text{–}95.1\%$ (`BBB_HY|LIQ_LOW`, $n=36$, pooled fallback: $75.0\%$).

## 7. Limitations & Future Extensions

Limitations: callable/convertible bonds are excluded; rare segments (`n < 30`) fall back to pooled calibration; synthetic data models stylized illiquidity. Extensions: OAS option trees, cross-sectional issuer graphs, and multi-horizon quantile ACI.

## 8. AI Assistance Audit Log

**Tools:** Gemini 4 Hydrogen (Antigravity) across M0–M9.  
**Bug Diagnosed (`AI-002`, `liquidity.py`):** AI initially wrote `vol_score = log1p(vol_90) / log1p(5e7)` with `0.50 * exp(-days_since / 30)`. Because `log1p(1e5) / log1p(5e7) ≈ 0.65`, thinly traded bonds compressed above `0.40`, starving `LIQ_LOW` below `n_min`, forcing `POOLED` fallback and inverting `w_med < w_low` in `M-5`. Re-anchoring relative volume (`log1p(vol / 1e5) / log1p(500)`) and recency (`exp(-days / 15)`) restored monotonic widths. Other real fixes (`AI-001` ACT/ACT zero-coupon ICMA anchoring, `AI-003` ASGI middleware deadlock, `AI-004` CLI `__main__` guard) live in `docs/AI_AUDIT_LOG.md`.
