# Spread-Conformal: Uncertainty-Quantified Fixed-Income Valuation

**Candidate:** Podili Sivaram Karthik Teja · **Roll No.:** `23BCE9779` · **University:** VIT-AP University  
**Problem:** Problem 2 — Illiquid Fixed-Income Valuation with Distribution-Free Uncertainty  
**Repository:** https://github.com/thedreamer975/Yubi/

## 1. Problem & Approach

Illiquid corporate bonds trade sporadically, making single point estimates misleading when evidence is stale or regimes shift. **Spread-Conformal** decomposes valuation into (1) an arbitrage-free Nelson-Siegel-Svensson (NSS) sovereign curve and (2) credit spread over curve via LightGBM quantile regressors wrapped in **Mondrian Conformalized Quantile Regression (CQR)**, paired with **Adaptive Conformal Inference (ACI)** for drift and an explicit **abstention gate**. Modeling spread eliminates pull-to-par non-stationarity while preserving exact coverage under monotone spread-to-price inversion.

## 2. Architecture & Design Decisions

`src/spreadconformal/` isolates `pricing/` (day-counts, schedules, DCF, Brent+Newton solver), `curve/` (NSS fit), `data/` (CSV validation, path confinement, synthetic generator), `features/` (strict `< asof` liquidity & halflife comparables), `models/` (LightGBM quantiles + baselines), `conformal/` (CQR, Mondrian, abstention, ACI), `engine/`, `api/` (FastAPI `/healthz`, `/value`), and `eval/`.

Key decisions (`docs/DECISIONS.md`):
- **Spread target + monotone price inversion** (`D-001`, `D-021`): stabilizes residuals and transfers spread coverage identically to clean prices.
- **Zero-pickle persistence** (`D-004`, `B-3`): LightGBM saves strictly as text; `pickle`/`eval`/`yaml.load` are banned.
- **Zero leakage** (`D-003`, `F-1`): features strictly filter `trade_date < asof`.

## 3. Mathematical Formulation

**1. Credit Spread Target:** For bond $i$ of tenor $\tau$ at date $t$ over NSS curve $c(\tau; \theta)$:

$$
s_{i,t} = \bigl(\mathrm{ytm}_{i,t} - c(\tau_i; \theta_t)\bigr) \times 100 \quad (\text{bps})
$$

**2. Quantile Regression:** LightGBM predicts conditional quantiles (sorted isotonically) under pinball loss $\rho(u) = u(\tau - \mathbf{1}[u < 0])$:

$$
\hat{q}_{\alpha/2}(x) \le \hat{q}_{0.5}(x) \le \hat{q}_{1-\alpha/2}(x)
$$

**3. Mondrian CQR Calibration:** Within each segment $k$ (`rating bucket` × `liquidity tier`) on chronological calibration data, nonconformity scores and finite-sample quantile $Q$ produce interval $C(x)$:

$$
E_i = \max\bigl(\hat{q}_{\alpha/2}(x_i) - s_i,\quad s_i - \hat{q}_{1-\alpha/2}(x_i)\bigr), \qquad p_k = \frac{\lceil (n_k + 1)(1 - \alpha) \rceil}{n_k}
$$

$$
Q_k = \mathrm{Quantile}_{p_k}(E_{i \in k}), \qquad C(x) = \bigl[\hat{q}_{\alpha/2}(x) - Q_k,\quad \hat{q}_{1-\alpha/2}(x) + Q_k\bigr]
$$

Segments with fewer than $30$ calibration rows fall back to `POOLED` ($+\infty$ if total $n < \alpha^{-1} - 1$).

**4. Adaptive Conformal Inference (ACI):** Online miscoverage feedback updates the target level after each observation, bounding long-run miscoverage deviation within $O(1 / (\gamma T))$:

$$
\alpha_{t+1} = \mathrm{clip}\bigl(\alpha_t + \gamma(\alpha - \mathrm{err}_t),\quad 0,\quad 0.99\bigr), \qquad \mathrm{err}_t = \mathbf{1}[s_t \notin C_t(x_t)]
$$

**5. Spread-to-Price Inversion:** Passing spread-implied yield bounds through strictly decreasing DCF clean price $P(y)$ transfers coverage ($\ge 1 - \alpha$) identically to price space:

$$
[y_{\mathrm{lo}}, y_{\mathrm{hi}}] = c(\tau; \theta_t) + \frac{[s_{\mathrm{lo}}, s_{\mathrm{hi}}]}{100}, \qquad [\mathrm{price}_{\mathrm{lo}}, \mathrm{price}_{\mathrm{hi}}] = \bigl[P(y_{\mathrm{hi}}),\quad P(y_{\mathrm{lo}})\bigr]
$$

## 4. Invariants & Correctness Verification

All **34 invariants** (`P-1..P-9`, `C-1..C-2`, `D-1..D-4`, `F-1..F-2`, `B-1..B-3`, `M-1..M-9`, `S-1..S-3`, `E-1..E-2`) in `docs/INVARIANTS.md` are **VERIFIED** (`237/237` tests passing, `94%` coverage, offline read-only Docker pass): yield-price round-trip ($<10^{-8}$), strict yield monotonicity, finite-difference duration ($<10^{-6}$), non-leakage (`F-1`), 1000-trial exchangeable CQR (`M-8`), and `4xx`-only API hardening (`S-1`).

## 5. Adversarial & Stress Scenarios

All 8 adversarial scenarios (`docs/INVARIANTS.md`) pass: zero comparables (`NO_COMPARABLES`), 400-day stale trades (`STALE_DATA`), 45-year tenors (`OUT_OF_SUPPORT`), and tiny calibration sets ($Q=+\infty$, `INSUFFICIENT_CAL`) abstain cleanly; malformed CSV/API inputs, `=cmd` injection, `NaN`/`inf`, duplicate ISINs, and future trades reject safely. Under $+100\text{ bp}$ rate and $+400\text{ bp}$ issuer shocks, static CQR degrades while ACI recovers coverage.

## 6. Quantitative Evaluation & Baselines

3-fold expanding walk-forward (`40` bonds × `120` days, seed `1337`, nominal $90\%$):

| Metric | Spread-Conformal | Last-Trade | Matrix |
|---|---:|---:|---:|
| Marginal / Answered Coverage | **90.42% / 90.22%** | — | — |
| Abstention Rate | **8.40%** | 0% | 0% |
| Spread MAE (bps) / Price MAE | **26.27 / 1.116** | 34.14 / 1.445 | 33.67 / 1.484 |
| Width (`LIQ_HIGH`/`MED`/`LOW`) | **94.60 / 129.26 / 158.01 bps** | — | — |
| Shock (Pre → Static → ACI) | **84.4% → 64.6% → 96.5%** | — | — |

Latency is **1.05 / 1.59 / 1.80 ms** (p50/p95/p99; **901.7 bonds/s**); `cli run` completes in **39.99 s** ($<180\text{ s}$). All segments with $n\ge 53$ cover $88.8\%\text{–}95.1\%$ (`BBB_HY|LIQ_LOW`, $n=36$, pooled: $75.0\%$).

## 7. Limitations & Future Extensions

Limitations: callable/convertible bonds excluded; segments with $n<30$ use pooled fallback; synthetic illiquidity. Extensions: OAS option trees, cross-sectional issuer graphs, and multi-horizon quantile ACI.

## 8. AI Assistance Audit Log

**Tools:** Gemini 4 Hydrogen (Antigravity) across M0–M9.  
**Bug Diagnosed (`AI-002`, `liquidity.py`):** AI wrote `vol_score = log1p(vol_90) / log1p(5e7)` with `0.50 * exp(-days_since / 30)`. Because `log1p(1e5) / log1p(5e7) ≈ 0.65`, thin bonds compressed above `0.40`, starving `LIQ_LOW` below `n_min`, forcing `POOLED` fallback and inverting `w_med < w_low` on `M-5`. Re-anchoring volume (`log1p(vol / 1e5) / log1p(500)`) and recency (`exp(-days / 15)`) restored monotonic widths. Additional real fixes (`AI-001` ACT/ACT zero-coupon ICMA period, `AI-003` ASGI middleware deadlock, `AI-004` CLI `__main__` guard) live in `docs/AI_AUDIT_LOG.md`.
