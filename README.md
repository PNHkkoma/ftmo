# FTMO Local ML Auto Trader V2

Private, local-first `EURUSD` research and execution system for an FTMO demo / 2-Step workflow. V2 keeps the deterministic V1 strategy as a benchmark, adds M15/H1/H4 decisions, LightGBM as the champion model family, XGBoost as a challenger, and two independent risk guardians in FastAPI and MT5.

The safe default is `DRY_RUN`. The software does not promise profitability and never promotes an account or model automatically.

## Architecture

```text
MT5 EA/exporter -> FastAPI -> deterministic candidate -> local ML/EV gate -> signed response
                      |                                      |
                  PostgreSQL                            model registry
                      |
              Redis lock availability (auto modes only)

Separate trainer container: 12 CPU threads, 16 GB RAM cap, read-only raw data
```

The API does not expose arbitrary BUY/SELL endpoints. The EA executes only an unexpired, account-bound HMAC instruction, only in an explicitly selected auto mode, and applies its own risk cap and equity checks again.

## Install and dry run

```powershell
Copy-Item .env.example .env
# Replace all secrets and keep EXECUTION_MODE=DRY_RUN.
python -m pip install -e ".\backend[dev]"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

For Linux/Docker:

```bash
cp .env.example .env
docker compose up -d --build
```

PostgreSQL and Redis have no host port. Caddy is the intended public boundary; API port 8000 is loopback-only.

## Data and training on a 32 GB server

Export closed EURUSD M15/H1/H4 bars with `mt5/FtmoDataExporter.mq5`, copy the CSV files to `data/imports/`, then run:

```bash
make data-quality CSV=data/imports/EURUSD_M15.csv
make build-dataset M15=data/imports/EURUSD_M15.csv H1=data/imports/EURUSD_H1.csv H4=data/imports/EURUSD_H4.csv SPREAD_PIPS=0.8 COST_PIPS=1.0 DATASET=data/eurusd_v2.parquet
docker compose --profile training run --rm trainer python scripts/train_models.py --dataset data/eurusd_v2.parquet --model-id eurusd-v2-001 --threads 12
make evaluate-models MODEL_ID=eurusd-v2-001
```

Training is offline only. It uses chronological 60/20/20 train/calibration/test partitions, rejects single-class partitions, records data/model hashes and test metrics, and writes only to `models/challengers/`. Promotion requires a separate evidence file and typed confirmation:

```bash
python scripts/promote_model.py --model-id eurusd-v2-001 --evidence reports/eurusd-v2-001-evidence.json
```

## Intended lifecycle

1. Install and validate configuration.
2. Run `DRY_RUN`.
3. Import/backfill and validate real MT5 data.
4. Build a leakage-safe dataset and train locally.
5. Run walk-forward, cost stress, FTMO limit simulation, and Monte Carlo checks.
6. Promote a champion manually only if the evidence gates pass.
7. Run `SHADOW` and compare live/backtest features.
8. Use `DEMO_AUTO` on repeated FTMO Free Trials with an allowlisted account.
9. Re-evaluate drift, execution quality, risk, and current official FTMO rules.
10. Optionally move manually to `PAID_EVALUATION`.
11. Optionally move manually to `FUNDED`; risk must not increase.

Steps 10–11 are never guaranteed. `AUTO_PROMOTION=false`, `DEMO_ONLY=true`, and `LIVE_TRADING=false` remain hard configuration invariants in this implementation.

## Checks and operations

```bash
make test
make lint
make backtest
make monte-carlo TRADES=path/to/completed_trades.csv
docker compose config --quiet
```

Admin actions are limited to status, pause, and resume under a separate `X-Admin-Secret`. See [operations](docs/operations.md), [V2 architecture](docs/architecture_v2.md), [manual promotion gates](docs/promotion_checklist.md), [MT5 setup](mt5/README_MT5.md), and [verified setup status](SETUP_STATUS_V2.md).
