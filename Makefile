.PHONY: demo test lint typecheck security tf sync-data check docker-demo

PY ?= .venv/bin/python
PIP ?= .venv/bin/pip

.venv:
	python3 -m venv .venv
	$(PIP) install -e ".[dev]"

sync-data:
	python3 scripts/sync_site_data.py

demo: .venv sync-data
	AEGIS_LLM_MODE=fake AEGIS_DATA_BACKEND=duckdb AEGIS_RAG_MODE=local $(PY) -m aegis

test: .venv sync-data
	$(PY) -m pytest -q
	node --test tests/js/*.test.mjs

lint: .venv
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests

typecheck: .venv
	$(PY) -m mypy src

security: .venv
	$(PY) -m bandit -c pyproject.toml -r src -q
	$(PY) -m pip_audit

tf:
	terraform fmt -check -recursive terraform
	cd terraform/envs/dev && terraform init -input=false && terraform validate && terraform plan -input=false -lock=false -refresh=false -var-file=ci.tfvars -var='access_token=dummy-ci-token'
	cd terraform/envs/prod && terraform init -input=false && terraform validate && terraform plan -input=false -lock=false -refresh=false -var-file=ci.tfvars -var='access_token=dummy-ci-token'
	cd terraform/bootstrap && terraform init -input=false && terraform validate && terraform plan -input=false -lock=false -refresh=false -var-file=ci.tfvars -var='access_token=dummy-ci-token'

docker-demo:
	docker compose up --build

check: lint typecheck test security
