# CODE_STYLE.md: Coding Standards & Self-Review Checklist

> Derived from `docs/AGENT_INSTRUCTIONS.md` §2 and project engineering standards (see `D-011`).
> Run the self-review checklist at the bottom before every commit.

## 1. Philosophy
- Write the way a careful human engineer would: small functions, specific names, shallow nesting, early returns.
- Comments explain **why** (invariants, financial conventions, non-obvious edge cases) and never narrate **what**.
- No over-engineering, no speculative abstractions, no unused helpers, no boilerplate.
- One responsibility per file inside `src/spreadconformal/<module>/`.

## 2. Types, Numerics, and Purity
- Python 3.11-compatible syntax (no 3.12-only PEP 695 `type` statements), full type annotations, `mypy --strict` clean.
- Use `dataclasses` (`frozen=True` where immutable) or `pydantic` models for all module contracts.
- `float64` throughout for financial/numerical computations; never return silent `NaN` or `inf` where finite values are expected.
- No hidden randomness: every stochastic routine accepts an explicit `seed: int` or `np.random.Generator`.
- Pricing and conformal modules are pure and deterministic; file/network I/O lives only in `data/`, `api/`, `cli.py`, and `eval/report.py`.

## 3. Errors, Config, and Logging
- Raise typed domain exceptions from `spreadconformal.errors` (`PricingError`, `DataValidationError`, `InsufficientEvidence`, `CurveError`, `ConfigError`).
- Never use bare `except:` or swallow failures into fallback defaults.
- All hyperparameters and operational limits live in `spreadconformal.config.Settings` (`SPREADCONF_` env prefix). No `os.environ`/`os.getenv` outside `config.py`.
- Use standard `logging` with structured messages; never log secrets, PII, or raw input rows.

## 4. Docstrings and Formatting
- Every public function and class has a concise docstring stating its contract, formula, or market convention.
- Formatted and linted with `ruff` (`line-length = 100`, E/F/I/B/UP/SIM/S/N rules configured in `pyproject.toml`).
- Model persistence via LightGBM text format only; never `pickle` or `joblib`.

## 5. Pre-Commit Self-Review Checklist
- [ ] Every changed function is small, focused, and has shallow nesting / early returns.
- [ ] No duplicated logic across the diff or against existing helpers.
- [ ] All public functions/classes have concise docstrings with formulas/conventions where applicable.
- [ ] Comments explain WHY, not WHAT; existing unrelated comments/docstrings are preserved.
- [ ] `mypy --strict` passes on all touched source modules; no `# type: ignore` without justification.
- [ ] `ruff check` and `ruff format --check` pass with zero warnings.
- [ ] No hardcoded magic numbers, no `os.environ` outside `config.py`, no forbidden calls (`eval`, `exec`, `pickle`, unsafe `yaml.load`).
- [ ] `PROGRESS.md` is updated and `make gate` (or `python scripts/gate.py`) is green.
