.PHONY: install local dev test lint data-quality build-dataset train-models evaluate-models walk-forward monte-carlo backtest backtest-v1 backtest-v2-rules backtest-v2-ml shadow-report deploy logs backup

install:
	python -m pip install -e "./backend[dev]"

local:
	python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

dev:
	docker compose up -d --build

test:
	python -m pytest -q backend/tests

lint:
	python -m ruff check backend backtest scripts

data-quality:
	python scripts/data_quality.py $(CSV)

build-dataset:
	python scripts/build_dataset.py --m15 $(M15) --h1 $(H1) --h4 $(H4) --spread-pips $(SPREAD_PIPS) --round-trip-cost-pips $(COST_PIPS) --output $(DATASET)

train-models:
	python scripts/train_models.py --dataset $(DATASET) --model-id $(MODEL_ID) --threads $(or $(THREADS),12)

train-lgbm train-xgb: train-models

evaluate-models:
	python scripts/evaluate_models.py --model-id $(MODEL_ID)

walk-forward:
	python backtest/walk_forward.py

monte-carlo:
	python scripts/monte_carlo.py $(TRADES)

backtest:
	python backtest/run.py --help

backtest-v1 backtest-v2-rules backtest-v2-ml:
	python backtest/run.py $(TRADES) --output reports/$@.json

shadow-report:
	python scripts/shadow_report.py --database-url $(DATABASE_URL)

deploy:
	sh scripts/deploy.sh

logs:
	docker compose logs -f api

backup:
	sh scripts/backup.sh
