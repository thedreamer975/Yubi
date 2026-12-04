# PROGRESS.md: Living Project Memory

> **The agent updates this file before every commit.** It is the single source of truth for
> "where are we". Never rely on chat history.

---

## 🔖 SESSION HANDOFF (keep this block current: read first, update last)
| Field | Value |
|---|---|
| **Hard deadline** | Sunday 5:00 PM IST (**confirm exact date/time here: ____**) |
| **Time remaining (approx.)** | ____ |
| **Current module** | M0 (not started) |
| **Last green commit SHA** | none yet |
| **Next concrete action** | Create repo skeleton and run `make gate` |
| **Open blockers** | none |
| **Descoped so far** | none |
| **Candidate details (for submission)** | Name: ____ · College/Roll: ____ · Repo URL: ____ |

---

## 📊 Module Status Board
Status: `TODO` · `IN_PROGRESS` · `BLOCKED` · `DONE` · `DESCOPED`

| # | Module | Tier | Status | Tests (pass/total) | Coverage | Security review | Last SHA |
|---|---|---|---|---|---|---|---|
| M0 | Scaffold & tooling | A | TODO | - | - | - | - |
| M1 | Pricing core | A | TODO | - | - | - | - |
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
