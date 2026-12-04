# Spread-Conformal

Distribution-free, coverage-guaranteed valuation for illiquid fixed-income instruments. Instead of returning false-precision point estimates when trades are scarce or regimes shift, Spread-Conformal prices bonds from spread-over-curve predictions wrapped in **Mondrian Conformalized Quantile Regression (CQR)**, adapts to drift via **Adaptive Conformal Inference (ACI)**, and explicitly returns `ABSTAIN` with typed reason codes when evidence is insufficient.

---

## One-Command End-to-End Run (< 3 min)

### Local Python 3.12 (`.venv`)

```bash
make setup
make run
```

Or on Windows / cross-platform without `make`:

```bash
python scripts/gate.py run
```

Running `run` executes the sample snapshot valuation (`data/sample/`), a 3-fold expanding-window walk-forward evaluation (`40` synthetic bonds × `120` trading days, seed `1337`), the injected rate + issuer credit shock experiment, and latency benchmarking, writing:

- `outputs/report.html` — self-contained interactive-free SVG reliability, width-by-liquidity, and ACI shock recovery report
- `outputs/summary.json` — machine-readable metrics and per-segment breakdowns

### Offline Docker Run

```bash
docker build -t spreadconformal:submission .
docker run --rm --network none -v "$(pwd)/outputs:/app/outputs" spreadconformal:submission
```

Runs strictly offline after build as non-root `appuser` (read-only rootfs compatible when `/tmp` is tmpfs and `/app/outputs` is writable).

---

## Pipeline Architecture

```text
data/ (bonds, trades, curve CSV) ──► validation + snapshot ──► NSS curve fit (zero/par curve)
                                                                       │
┌──────────────────────────────────────────────────────────────────────┘
▼
features/ (strict < asof: liquidity score & tier, comparable spreads, carry/roll)
   │
   ├──► models/ (LightGBM quantile regressors q_lo, q_med, q_hi + baselines)
   │
   ├──► conformal/ (Mondrian CQR per rating × liquidity tier, abstention gate, ACI)
   │
   └──► pricing/ (spread → YTM → dirty/clean price, accrued, duration, DV01)
          │
          ▼
     engine/Valuation (point estimate, monotone [lo, hi] price/yield/spread, comparables, reason code)
```

Note the **price-yield inversion** enforced throughout `engine/`: `price_lo = P(ytm_from_spread(s_hi))` and `price_hi = P(ytm_from_spread(s_lo))`.

---

## CLI & API Usage

### CLI

- `python -m spreadconformal.cli smoke` — verify configuration and environment
- `python -m spreadconformal.cli run` — full walk-forward, shock experiment, and HTML/JSON report
- `python -m spreadconformal.cli value --bonds data/sample/bonds.csv --trades data/sample/trades.csv --curve data/sample/curve.csv --asof 2025-11-15 --out outputs/sample_valuations.json` — value a CSV snapshot as of a date

### FastAPI Service (`spreadconformal.api.app`)

Exposes:
- `GET /healthz` — service health and model status
- `POST /value` — hardened batch valuation endpoint (`MAX_BATCH` / body cap, per-IP token-bucket rate limiter, pure ASGI guard middleware, `4xx` on invalid payloads)

---

## Key Benchmark Results (Walk-Forward, 40×120 Synthetic, Seed 1337)

| Metric | Value | Target / Baseline |
|---|---|---|
| Marginal coverage (nominal 90%) | **90.42%** (`n = 1440`) | 90% ± 3 pp |
| Abstention / covered on answered | **8.40%** abstained / **90.22%** covered (`n = 1319`) | Selective coverage |
| Mean interval width (`LIQ_HIGH` / `MED` / `LOW`) | **94.60 / 129.26 / 158.01 bps** (avg `119.86 bps`) | Monotone widening |
| Point MAE (spread / price) | **26.27 bps / 1.116** | Beats Last-Trade (`34.14 bps / 1.445`) & Matrix (`33.67 bps / 1.484`) |
| +100 bp rate + +400 bp issuer credit shock | Static CQR drops `84.4% → 64.6%`; **ACI recovers to `96.5%`** | Drift resilience |
| Valuation latency / throughput | **1.05 / 1.59 / 1.80 ms** (p50/p95/p99), **901.7 bonds/s** | Real-time ready |

---

## Verification & Quality Gates

```bash
make lint      # ruff check, ruff format --check, mypy --strict src/spreadconformal
make test      # pytest with coverage (>=90% global, >=95% pricing/ & conformal/)
make security  # bandit, tests/security/*, secret scan, pip-audit -r requirements.lock
make gate      # runs lint + test + security sequentially
```

All Python dependencies are exact-pinned in `requirements.in` / `requirements-dev.in` and hash-locked in `requirements.lock` / `requirements-dev.lock`.

---

## Repository Map

```text
src/spreadconformal/
  cli.py, config.py, errors.py       # Settings, path confinement, CLI entrypoints
  pricing/                           # daycount, schedule, bond DCF/Greeks, Brent+Newton yield solver
  curve/                             # Nelson-Siegel-Svensson curve evaluation & bounded least-squares fit
  data/                              # CSV schema, non-strict validation, CSV-injection checks, synth generator
  features/                          # leakage-safe (< asof) liquidity scoring & comparable spread features
  models/                            # seeded LightGBM quantile regressors & last-trade/matrix baselines
  conformal/                         # CQR, Mondrian segment calibration, abstention gate, ACI drift tracker
  engine/                            # Valuation dataclass & ValuationEngine orchestrating spread->price bounds
  api/                               # FastAPI service (/healthz, /value) with ASGI body/rate-limit middleware
  eval/                              # metrics, expanding-window walk-forward, shock tests, HTML/JSON reports
tests/
  unit/, invariants/, integration/, security/   # P-1..P-9, C-1..C-2, D-1..D-4, F-1..F-2, B-1..B-3, M-1..M-9, S-1..S-3, E-1..E-2
docs/                                # PROBLEM.md, ARCHITECTURE.md, INVARIANTS.md, DECISIONS.md, SECURITY.md, AI_AUDIT_LOG.md
scripts/gate.py                      # Cross-platform runner for lint, test, security, lock, and run
```
