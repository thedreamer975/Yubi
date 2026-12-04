# SECURITY.md: Checklist Applied to Every Module

Run the relevant sections at Step 8 of the Module Loop. Record findings and fixes in `PROGRESS.md`.
Automated checks live in `make security`. Manual checks are ticked per module in PROGRESS.md.

## 1. Automated gates (`make security`)
| Tool | Purpose | Must pass |
|---|---|---|
| `bandit -r src/` | Static security analysis of Python | No MEDIUM/HIGH findings |
| `pip-audit -r requirements.lock` | Known CVEs in pinned dependencies | No unresolved vulnerabilities (document any accepted exception in DECISIONS.md) |
| `gitleaks` or `detect-secrets` | Secrets in repo and history | Zero findings |
| `tests/security/*` | Project-specific abuse tests | All pass |
| `hadolint Dockerfile` (if available) | Docker best practices | No errors |

## 2. Input handling (data loader, CLI, API)
- [ ] Every external input goes through pydantic or explicit validation before use
- [ ] File size limit (`MAX_FILE_MB`) and row limit (`MAX_ROWS`) enforced **before** full parse
- [ ] Numeric sanity: reject NaN, ±inf, absurd magnitudes (price ∉ (0, 1000), coupon ∉ [0, 50], tenor ∉ (0, 100])
- [ ] Date sanity: maturity > issue; asof within plausible range; no year 0001 or 9999 tricks
- [ ] Text fields: max length, normalized unicode, control characters stripped
- [ ] **CSV/formula injection**: reject or neutralize leading `= + - @ \t \r` in text cells
- [ ] Duplicate keys (ISIN) handled deterministically, never silently merged
- [ ] File paths resolved and confined to an allowed base directory (no `..`, no symlink escape)

## 3. Code safety
- [ ] No `eval`, `exec`, `pickle`, `marshal`, `yaml.load` (use `safe_load`), `subprocess` with `shell=True`
- [ ] Models persisted as LightGBM text only; never unpickle anything
- [ ] No dynamic imports from user-controlled strings
- [ ] No global mutable state shared across requests (API is stateless apart from the loaded read-only model)
- [ ] Exceptions are typed; error messages exclude internals and file contents

## 4. API hardening (M7)
- [ ] Body size cap and batch cap (`MAX_BATCH`); timeout per request
- [ ] 422 for validation errors, 4xx for client errors, never 500 for bad input
- [ ] Generic error body for unexpected failures; stack traces only in server logs
- [ ] Simple rate limiting (token bucket) and request-ID logging
- [ ] CORS closed by default; no wildcard
- [ ] Bind to `0.0.0.0` only inside the container; document it
- [ ] No endpoint accepts filesystem paths from clients

## 5. Numerical and ML safety (a "security" issue for a pricing engine)
- [ ] No silent NaN propagation: assert finite at module boundaries
- [ ] Interval ordering enforced (`lo ≤ point ≤ hi`) after every transformation
- [ ] Solver failures raise `PricingError` and are never swallowed into a default value
- [ ] Prices clipped only to documented physical bounds, and the clip is recorded in the output
- [ ] **No data leakage** (F-1), since leaked evaluation inflates coverage and is a correctness bug
- [ ] Seeds explicit; no reliance on global RNG state
- [ ] Adversarial inputs (extreme tenor/coupon/rating) lead to ABSTAIN, never to a confident number

## 6. Supply chain and container
- [ ] All Python deps pinned with `==` and hashes in `requirements.lock`
- [ ] Base image pinned (digest or exact tag); multi-stage build; final image has no compilers or pip cache
- [ ] Runs as **non-root** user; read-only filesystem compatible (writes only to `/app/outputs`)
- [ ] `.dockerignore` excludes `.git`, `.env`, tests data, and caches
- [ ] No network access required at runtime (`make run` works offline once built)
- [ ] No secrets in the image, repo, or logs. `.env` is git-ignored and `.env.example` is provided if needed

## 7. Privacy and logging
- [ ] Logs contain ISINs and aggregate stats only: no raw rows, no personal data
- [ ] Log level configurable; default INFO
- [ ] Outputs directory contains only generated artifacts

## 8. Per-module security log template (copy into PROGRESS.md)
```
Security review, Module Mx
- Automated gates: bandit ✅/❌ | pip-audit ✅/❌ | secrets ✅/❌
- Manual checklist sections applied: [2, 3, 5 ...]
- Findings: <none | list>
- Fixes: <commit SHA / description>
```
