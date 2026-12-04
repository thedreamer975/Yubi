# ARCHITECTURE.md: Module Contracts, Data Schemas, Math

This is the **interface contract** between modules. If you change a signature, update this file
and `DECISIONS.md` in the same commit.

## 1. Data flow
```
 bonds.csv ─┐
 trades.csv ─┼─► data.loader ─► data.validation ─► MarketSnapshot
 curve.csv ─┘                                          │
                                                       ▼
 curve.fit (NSS) ◄──────────────── G-sec yields    features.build
        │                                  (liquidity, comparables, rating, tenor…)
        ▼                                              │
  spread = ytm − curve(t)  (label, in bps)             ▼
                                              models.quantile_gbm  → q_lo, q_med, q_hi (spread bps)
                                                       │
                                                       ▼
                                   conformal.cqr / mondrian (+aci)  → [lo, hi] spread
                                                       │
                                                       ▼
                                    conformal.abstain → tier / ABSTAIN + reason
                                                       │
                                                       ▼
                          engine.valuation: spread → yield → price (monotone map)
                                                       │
                                                       ▼
                                      JSON / HTML report / API response
```

## 2. Core types (`engine/types.py`, `data/schema.py`)
```python
@dataclass(frozen=True)
class Bond:
    isin: str
    issuer: str
    rating: str             # e.g. "AAA", "AA+", "A-", "BBB"
    sector: str
    coupon: float           # % p.a., e.g. 9.25
    frequency: int          # payments per year: 0 (zero-coupon), 1, 2, 4, 12
    daycount: str           # "ACT/365F" | "ACT/360" | "30/360" | "30E/360" | "ACT/ACT"
    issue_date: date
    maturity_date: date
    face: float = 100.0

@dataclass(frozen=True)
class Trade:
    isin: str
    trade_date: date
    price: float | None     # clean price per 100, OR
    ytm: float | None       # % p.a. (one of the two required)
    volume: float           # face value traded

@dataclass(frozen=True)
class Valuation:
    isin: str
    asof: date
    status: Literal["OK", "ABSTAIN"]
    price_point: float | None
    price_lo: float | None
    price_hi: float | None
    yield_point: float | None
    yield_lo: float | None
    yield_hi: float | None
    confidence_tier: Literal["HIGH", "MEDIUM", "LOW", "ABSTAIN"]
    abstain_reason: str | None
    comparables: list[ComparableUsed]     # (isin, weight, age_days, spread_bps)
    drivers: list[tuple[str, float]]      # (feature, contribution bps)
    nominal_coverage: float               # e.g. 0.90
    calibration_segment: str              # e.g. "AA|LIQ_LOW" or "POOLED"
```

## 3. Public function signatures (the contract)

### pricing
```python
year_fraction(d1: date, d2: date, convention: str, *, ref_start: date|None=None,
              ref_end: date|None=None, freq: int|None=None) -> float
generate_schedule(issue: date, maturity: date, freq: int, *, adjust: str="none") -> list[date]
cashflows(bond: Bond, settle: date) -> list[tuple[date, float]]
accrued_interest(bond: Bond, settle: date) -> float
dirty_price(bond: Bond, settle: date, ytm: float) -> float     # ytm in % p.a.
clean_price(bond: Bond, settle: date, ytm: float) -> float
yield_from_price(bond: Bond, settle: date, clean: float) -> float
modified_duration(...)-> float ; convexity(...) -> float ; dv01(...) -> float
```
Compounding convention: periodic at the coupon frequency `f`: `DF = (1 + y/f)^(-f·τ)`, with `τ` the
year fraction from settle to the cash-flow date under the bond's convention (ICMA street convention).
Zero-coupon: `f` treated as 1 for discounting unless specified (document in DECISIONS).

### curve
```python
nss_yield(t: float, params: NSSParams) -> float
fit_nss(tenors: np.ndarray, yields: np.ndarray, *, seed: int) -> Curve
Curve.yield_at(t: float | np.ndarray) -> float | np.ndarray
Curve.df(t) -> ...
to_spread_bps(ytm: float, tenor: float, curve: Curve) -> float
ytm_from_spread(spread_bps: float, tenor: float, curve: Curve) -> float
```

### data
```python
load_bonds(path: Path, mapping: ColumnMapping | None = None, *, strict: bool=False) -> LoadResult
load_trades(path: Path, mapping=..., strict=False) -> LoadResult
load_curve(path: Path, ...) -> LoadResult
validate(...) -> ValidationReport           # all errors, with row numbers
generate_synthetic(n_bonds: int, n_days: int, seed: int, *, shocks: ShockSpec|None=None) -> SyntheticDataset
```
`SyntheticDataset` carries the **true** spread for every (bond, day), used only by the evaluation harness, never by features.

### features
```python
build_features(snapshot: MarketSnapshot, asof: date, isins: Sequence[str]) -> FeatureFrame
find_comparables(target: Bond, snapshot, asof, *, halflife_days: float, k: int) -> list[Comparable]
```
`FeatureFrame` rows are strictly a function of data with timestamp **< asof** (see F-1).

### models
```python
class SpreadQuantileModel:
    def fit(self, X, y, *, alphas=(0.05, 0.5, 0.95), seed=0) -> Self
    def predict(self, X) -> QuantilePreds         # q_lo, q_med, q_hi, monotone-fixed
    def save(self, path) / load(path)              # LightGBM text format ONLY
```

### conformal
```python
cqr_correction(q_lo, q_hi, y, alpha) -> float                  # may return +inf if n too small
apply_cqr(q_lo, q_hi, Q) -> tuple[ndarray, ndarray]
class MondrianCQR: fit(segments, q_lo, q_hi, y, alpha, n_min) ; interval(segment, q_lo, q_hi)
class ACI: update(covered: bool) -> float ; alpha_t
decide_abstain(features, ess, staleness, support, width, segment_n, cfg) -> AbstainDecision
```

### engine
```python
class ValuationEngine:
    @classmethod fit(cls, snapshot, cfg, *, seed) -> Self
    def value(self, isins, asof) -> list[Valuation]
```

## 4. Mathematical formulation (put a short version in SUBMISSION.md §4)

**Target.** For bond *i* at date *t*, `s_{i,t} = (ytm_{i,t} − c(τ_i; θ_t)) × 100` (bps), where `c` is the NSS curve at tenor `τ_i`.

**Model.** Quantile regression on `s`: estimate `q_{α/2}(x)` and `q_{1−α/2}(x)` by minimizing the pinball loss
`ρ_τ(u) = u(τ − 1[u<0])`.

**Conformal correction (CQR; Romano, Patterson and Candès 2019).** On a calibration set of size `n`:
`E_i = max(q_lo(x_i) − s_i, s_i − q_hi(x_i))`, `Q = Quantile_{⌈(n+1)(1−α)⌉/n}(E_1..E_n)`, interval `C(x) = [q_lo(x) − Q, q_hi(x) + Q]`.
Under exchangeability: `P(s ∈ C(x)) ≥ 1 − α`, and it is nearly tight (≤ `1 − α + 1/(n+1)`) for continuous scores.

**Mondrian.** Compute `Q_k` per segment `k`; guarantees segment-conditional coverage under within-segment exchangeability.

**Adaptive (Gibbs and Candès 2021).** `α_{t+1} = α_t + γ(α − err_t)`; long-run miscoverage → `α` for any sequence, with deviation `O(1/(γT))`.

**Spread → price.** `y = c(τ) + s/100`; `P(y)` strictly decreasing, so `[s_lo, s_hi] → [P(y_hi), P(y_lo)]`.
Because the map is monotone, **coverage in spread space transfers exactly to price space.** This is the central justification for modelling spread, and is the line to remember in the defense.

## 5. CSV formats (default; adapter accepts mappings)
`bonds.csv`: `isin,issuer,rating,sector,coupon,frequency,daycount,issue_date,maturity_date,face`
`trades.csv`: `isin,trade_date,price,ytm,volume`
`curve.csv`: `date,tenor_years,yield_pct`
Dates ISO `YYYY-MM-DD`. Ratings normalized to an ordinal scale in `config.py` (AAA=1 … D=default).

## 6. Config (`config.py`, a single source of truth)
`ALPHA=0.10`, `N_MIN_SEGMENT=30`, `COMP_HALFLIFE_DAYS`, `COMP_K`, `ACI_GAMMA`, `MAX_ROWS`,
`MAX_FILE_MB`, `MAX_BATCH`, `STALE_DAYS`, `ESS_MIN`, `SEED=1337`. No magic numbers elsewhere.
