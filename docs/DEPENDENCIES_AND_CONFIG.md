# DEPENDENCIES_AND_CONFIG.md: Requirements, Environment, Config

Real-project hygiene. Reproducible builds are a **hard mandate** (unpinned deps mean instant failure),
and config handling is something reviewers read.

## 1. Python and dependency files

| File | Purpose | Committed |
|---|---|---|
| `.python-version` | Exact interpreter (e.g. `3.11.9`) | yes |
| `requirements.in` | **Direct runtime** deps only, each pinned with `==` | yes |
| `requirements-dev.in` | Dev/test/security tools (`-r requirements.in` + pytest, hypothesis, ruff, mypy, bandit, pip-audit, pip-tools or uv) | yes |
| `requirements.lock` | Fully resolved runtime set (transitives included) **with hashes** | yes |
| `requirements-dev.lock` | Same, for dev | yes |
| `pyproject.toml` | Package metadata and tool config (ruff, mypy, pytest, coverage). **No dependency versions duplicated here** | yes |

### Rules
- Generate locks, never hand-edit: `make lock` runs
  `uv pip compile requirements.in --generate-hashes -o requirements.lock` (or `pip-compile --generate-hashes`).
- Install with hash enforcement: `pip install --require-hashes -r requirements.lock`.
- **Runtime and dev are separate.** The Docker image installs `requirements.lock` only; it contains no pytest, ruff, or compilers.
- Add a dependency only if it earns its place: justify in `DECISIONS.md` if it is not in the planned stack
  (numpy, scipy, pandas, lightgbm, pydantic, pydantic-settings, fastapi, uvicorn). Remove unused ones (`make deps-check` runs `pip check` + a scan for unused imports).
- Upgrade deliberately: `make lock-upgrade`, then the full gate, then commit the lock diff on its own.
- `pip-audit -r requirements.lock` must be clean (see SECURITY.md).
- No `latest`, no `>=`, no git/URL dependencies, no `--extra-index-url`.

## 2. Environment variables and `.env`

**This project needs no secrets.** All inputs are files and parameters. So `.env` carries only operational
settings, and a leaked `.env` would reveal nothing sensitive. Keep it that way: if a secret ever appears, it never goes in the repo.

### Config layers (precedence, highest first)
1. CLI flags (e.g. `--alpha 0.05`), which are useful for live-defense "what if the constraint changes?" demos
2. Process environment variables, prefixed `SPREADCONF_`
3. `.env` file (local development only)
4. Defaults in `config.py`

### What belongs where
| Kind | Example | Lives in |
|---|---|---|
| Scientific / model parameters (affect results) | `ALPHA`, `N_MIN_SEGMENT`, `ACI_GAMMA`, `COMP_HALFLIFE_DAYS`, `SEED` | Defaults in `config.py`; overridable via env/CLI; **always logged at startup and written into the output report** so any result is reproducible |
| Operational settings | `DATA_DIR`, `OUTPUT_DIR`, `LOG_LEVEL`, `API_HOST`, `API_PORT`, `MAX_FILE_MB`, `MAX_ROWS`, `MAX_BATCH`, `RATE_LIMIT_PER_MIN` | Env / `.env` with defaults |
| Secrets | none | n/a |

### Implementation rules
- `config.py` defines one `Settings(BaseSettings)` class (pydantic-settings, `env_prefix="SPREADCONF_"`), instantiated once and passed down explicitly. **No `os.environ` reads scattered through the code.**
- Every field is typed and range-validated (`alpha` ∈ (0, 0.5), limits > 0, `log_level` in an allowed set). Invalid config **fails at startup** with a clear message naming the variable.
- Paths are resolved and confined to allowed directories (SECURITY.md §2).
- `Settings` is immutable (`frozen=True`). Tests build their own `Settings(...)` or use `monkeypatch.setenv`; **tests never read a real `.env`**.
- Log the effective non-secret config once at startup (INFO).

### Files
- `.env.example` is **committed**, listing every variable with a safe default and a one-line comment. No real values.
- `.env` is **git-ignored** and never copied into the image.
- Docker: pass settings at run time (`docker run --env-file .env.example ...` or `-e SPREADCONF_ALPHA=0.05`).
  `make run` must work with **zero** env setup, using defaults.

### `.env.example` (create in M0)
```
# Operational settings. No secrets are required by this project.
SPREADCONF_LOG_LEVEL=INFO
SPREADCONF_DATA_DIR=./data
SPREADCONF_OUTPUT_DIR=./outputs
SPREADCONF_MAX_FILE_MB=50
SPREADCONF_MAX_ROWS=500000
SPREADCONF_MAX_BATCH=1000
SPREADCONF_API_HOST=127.0.0.1
SPREADCONF_API_PORT=8000
SPREADCONF_RATE_LIMIT_PER_MIN=600

# Model parameters (defaults live in code; override to experiment, logged at startup)
SPREADCONF_ALPHA=0.10
SPREADCONF_N_MIN_SEGMENT=30
SPREADCONF_ACI_GAMMA=0.01
SPREADCONF_SEED=1337
```

## 3. `.gitignore` (minimum)
```
.env
.venv/  __pycache__/  *.pyc  .pytest_cache/  .mypy_cache/  .ruff_cache/  .coverage  htmlcov/
outputs/  *.egg-info/  dist/  build/  .DS_Store  .idea/  .vscode/
*.pkl  *.joblib        # no pickled artifacts, ever
```
Commit `data/sample/` (small, generated, reproducible). Never commit large data, model binaries, or reports.

## 4. `.dockerignore` (minimum)
```
.git  .env  .venv  tests/  docs/  outputs/  __pycache__  .pytest_cache  .mypy_cache  .ruff_cache  *.md (except README if needed)
```
Note: if the image must run the tests or sample data, copy those explicitly rather than weakening the ignore list.

## 5. Dockerfile rules (reinforces SECURITY.md §6)
- Base image pinned by digest or exact tag (`python:3.11.9-slim@sha256:...`).
- Multi-stage: build stage installs from the hashed lock into a venv or wheelhouse; final stage copies only the venv and `src/`.
- `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1`.
- Non-root user; writable only `/app/outputs`; `HEALTHCHECK` for the API entrypoint.
- Default `CMD` runs the end-to-end sample evaluation (the one-command mandate).

## 6. Makefile targets this file adds
```
make lock          # regenerate requirements.lock / requirements-dev.lock with hashes
make lock-upgrade  # deliberate upgrade
make deps-check    # pip check + unused-import scan
make setup         # create venv, install requirements-dev.lock with --require-hashes
```

## 7. Tests that enforce this (maps to INVARIANTS E-2)
- Every line in `requirements.in` uses `==`; the lock exists and every entry has hashes.
- `.env` is git-ignored and `.env.example` contains every field in `Settings` (no drift).
- `Settings` rejects out-of-range values (`alpha=0`, `alpha=0.9`, negative limits) and unknown log levels.
- No `os.environ` / `os.getenv` outside `config.py` (static check, in the same spirit as S-2).
