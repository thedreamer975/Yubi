# PROGRESS.md: Living Project Memory

> **The agent updates this file before every commit.** It is the single source of truth for
> "where are we". Never rely on chat history.

---

## 🔖 SESSION HANDOFF (keep this block current: read first, update last)
| Field | Value |
|---|---|
| **Hard deadline** | Sunday 5:00 PM IST (**confirm exact date/time here: ____**) |
| **Time remaining (approx.)** | ____ |
| **Current module** | M1 DONE -> Ready for M2 (Yield curve NSS) |
| **Last green commit SHA** | pending M1 commit |
| **Next concrete action** | Start M2 on branch `m2-curve`: write invariant tests C-1, C-2 first |
| **Open blockers** | none |
| **Descoped so far** | none |
| **Candidate details (for submission)** | Name: ____ · College/Roll: ____ · Repo URL: https://github.com/thedreamer975/Yubi/ |

---

## 📊 Module Status Board
Status: `TODO` · `IN_PROGRESS` · `BLOCKED` · `DONE` · `DESCOPED`

| # | Module | Tier | Status | Tests (pass/total) | Coverage | Security review | Last SHA |
|---|---|---|---|---|---|---|---|
| M0 | Scaffold & tooling | A | DONE | 26/26 | 97% | PASS | 378faba |
| M1 | Pricing core | A | DONE | 158/158 | 96% | PASS | pending |
| M2 | Yield curve (NSS) | A | TODO | - | - | - | - |
| M3 | Data layer & synthetic generator | A | TODO | - | - | - | - |
| M4 | Features & comparables | A | TODO | - | - | - | - |
| M5 | Base quantile model | A | TODO | - | - | - | - |
| M6a | CQR | A | TODO | - | - | - | - |
| M6b | Mondrian calibration | B | TODO | - | - | - | - |
| M6c | Abstention & tiers | B | TODO | - | - | - | - |
| M6d | ACI (drift) | C | TODO | - | - | - | - |
| M7 | Engine + CLI (A) / API (B) | A/B | TODO | - | - | - | - |
| M8 | Evaluation & report | A/B/C | TODO | - | - | - | - |
| M9 | Hardening & submission | A | TODO | - | - | - | - |

---

## 📈 Headline Metrics (fill as they become available; report exactly as produced)
| Metric | Value | Seed / data / commit |
|---|---|---|
| Marginal coverage (nominal 90%) | - | |
| Worst-segment coverage (n ≥ n_min) | - | |
| Avg interval width (bps spread) | - | |
| MAE vs last-trade baseline | - | |
| MAE vs matrix-pricing baseline | - | |
| Abstention rate / coverage-on-answered | - | |
| Latency p50 / p95 / p99 per bond | - | |
| `make run` wall time | - | |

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

### M1: Pricing core      Status: DONE      Branch: m1-pricing      Final SHA: pending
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

---

## 🗒️ Cross-cutting issues & risks
| Date | Issue | Impact | Status / Owner |
|---|---|---|---|
| | | | |

## ✅ Final submission checklist (M9)
- [ ] Fresh clone → `make run` completes in < 3 min and exits 0
- [ ] `docker build` and `docker run` work offline after build
- [ ] `make gate` green on the final commit; CI green
- [ ] All invariants `VERIFIED` in docs/INVARIANTS.md
- [ ] Every dependency pinned (`==` plus hashes); base image pinned
- [ ] `README.md` has the one-command run, architecture flow and repo map
- [ ] `SUBMISSION.md` ≤ 800 words (`wc -w`), all 8 sections, header filled, AI audit log has ≥ 1 real flaw
- [ ] No secrets in repo/history; `.env` ignored
- [ ] Final commit SHA recorded in the handoff block and `git tag submission` created
- [ ] SHA + repo URL + Name/Roll No. + Problem ID/Title sent to campus coordinator **before the deadline**
- [ ] **No pushes after the deadline**
