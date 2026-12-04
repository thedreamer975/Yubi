.PHONY: setup lock lock-upgrade deps-check lint test security gate run

PYTHON ?= python

setup:
	$(PYTHON) -m venv .venv
	.venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
	.venv/bin/python -m pip install --no-deps -e .

lock:
	$(PYTHON) scripts/gate.py lock

lock-upgrade:
	$(PYTHON) scripts/gate.py lock-upgrade

deps-check:
	$(PYTHON) scripts/gate.py deps-check

lint:
	$(PYTHON) scripts/gate.py lint

test:
	$(PYTHON) scripts/gate.py test

security:
	$(PYTHON) scripts/gate.py security

gate:
	$(PYTHON) scripts/gate.py gate

run:
	$(PYTHON) scripts/gate.py run
