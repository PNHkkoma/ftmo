.PHONY: install run test lint check deploy

install:
	python -m pip install -e "./academy[dev]"

run:
	python -m uvicorn app.main:app --app-dir academy --host 127.0.0.1 --port 8000 --reload

test:
	python -m pytest -q academy/tests
	node --test "academy/tests/js/*.test.mjs"

lint:
	python -m ruff check academy

check: lint test

deploy:
	sh scripts/deploy.sh
