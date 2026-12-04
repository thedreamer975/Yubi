# CLAUDE.md: Agent Entry Point

> Copy this file to `AGENTS.md` too if you use a non-Claude coding agent.
> This file is intentionally short. It tells you what to read and in what order.

## Project in one line
**Spread-Conformal**: an illiquid fixed-income valuation engine that outputs a price
with a **distribution-free, coverage-guaranteed** confidence interval, and **abstains**
when evidence is too thin. (Yubi Campus Challenge, Problem 2.)

## MANDATORY read order at the start of EVERY session
1. `PROGRESS.md`: where we are, what is next, open blockers. **Read first.**
2. `docs/AGENT_INSTRUCTIONS.md`: how you must work (the Module Loop). **Follow exactly.**
3. `docs/CODE_STYLE.md`: how code must look and read. **Self-review against it before every commit.**
4. `docs/ARCHITECTURE.md`: module contracts and data schemas.
5. `docs/INVARIANTS.md`: the invariants and the tests that prove them.
6. `docs/SECURITY.md`: security checklist, applied to every module.
7. `docs/DEPENDENCIES_AND_CONFIG.md`: requirements, lockfiles, `.env`, settings. Read before touching deps or config.
8. `docs/PROBLEM.md`: only if you need the "why" or the scoring criteria.
9. `docs/DECISIONS.md` and `docs/AI_AUDIT_LOG.md`: skim the latest entries.

## Five rules that override everything else
1. **One module at a time.** Never start module N+1 until module N is `DONE` in `PROGRESS.md`.
2. **Tests first, from `docs/INVARIANTS.md`.** No module is done without its invariant tests passing.
3. **No hardcoding, no lookup-table answers, no overfitting.** Anything that would
   fail on unseen data gets the submission disqualified.
4. **Update `PROGRESS.md` before every commit.** It is the shared memory between sessions.
5. **Never push past the deadline.** Check the deadline recorded at the top of `PROGRESS.md`.

## Quick commands (defined in Makefile after M0)
```
make setup     # install pinned deps
make test      # unit + invariant + integration + security tests
make lint      # ruff + mypy
make security  # bandit + pip-audit + secret scan
make gate      # lint + test + security (must be green to finish a module)
make run       # end-to-end on sample data (<3 min)
```
