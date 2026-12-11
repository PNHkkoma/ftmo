# Setup status V2 — 2026-08-25

## Existing V1 preserved

- Yes. Requests without `bars_m15` still route through `baseline-v1`; its deterministic H4/H1 code and configurable prompt-free AI boundary remain available as a benchmark.
- The V1 refactor baseline was `18 passed` before V2 work. The combined final suite is listed below.
- Database initialization remains in `backend/migrations/001_initial.sql`.
- V2 is an additive migration in `backend/migrations/002_v2_ml.sql`. Existing PostgreSQL volumes must apply 002 manually; Compose init scripts only run on a new empty volume.
- Legacy `src/`, notification/prediction UI, Telegram control, direct Python MT5 order path, duplicate entrypoints and debug scripts remain removed by the preceding V1 refactor.

## V2 implemented

- Explicit `DRY_RUN -> SHADOW -> DEMO_AUTO -> PAID_EVALUATION -> FUNDED` state machine; adjacent, manual promotion only.
- M15 close trigger with 500 M15 + 300 H1 + 300 H4 closed bars, canonical DB ingestion and CSV exporter/importer.
- Shared leakage-safe feature pipeline, H4 regime, H1 setup, M15 entry timing, conservative cost-aware triple-barrier labels and purged chronological splits.
- Offline CPU LightGBM primary and XGBoost challenger, chronological 60/20/20 train/calibration/test partitions, sigmoid calibration, EV/consensus gates, drift primitive, immutable hashes/schema checks, and manual champion registry.
- A dedicated trainer Compose profile capped at 12 CPUs / 16 GB RAM to use a 32 GB physical server while retaining OS/API/PostgreSQL/Redis headroom.
- Backend and EA guardians: one position/order, 0.20% backend risk policy, 0.25% EA hard cap, stage/type/account allowlists, internal daily/weekly/total locks, profit lock, loss streak/cooldown, trade frequency, FTMO emergency buffers, spread/session/news/model/data staleness checks.
- Persistent DB locks and authenticated admin status/pause/resume only; there is no direct admin BUY/SELL route.
- Redis availability fails closed in automatic modes. DRY_RUN and SHADOW do not require Redis.
- HMAC-SHA256 trade instructions bound to signal/account/symbol/direction/risk/SL/TP/expiry, persistent EA signal replay protection, local equity checks, and 60-second heartbeat.
- Standard and Swing account profiles are supported; stage must match execution mode and the explicitly configured FTMO profile. Prague/CE(S)T boundaries use DST-safe timezone conversion.
- Event-driven M15 replay (next-bar entry, closed-history callback, conservative ambiguous-bar handling), transaction costs, internal/FTMO limit simulation, walk-forward window helper and Monte Carlo sequence stress.
- Expanded dashboard for account, strategy, ML, execution mode, heartbeats and locks; data quality, dataset, training, evaluation, shadow and backtest commands documented in `Makefile` and `README.md`.

## Commands actually run

```text
python -m pytest -q backend/tests
python -m ruff format backend backtest scripts
python -m ruff check backend backtest scripts --fix
python -m ruff check backend backtest scripts
python -m compileall -q backend backtest scripts
python -m pip install -e ".\backend[dev]"
python -c "import lightgbm,xgboost,pyarrow,redis,sklearn; ..."
docker compose config --quiet
docker compose config --services
docker info --format '{{.ServerVersion}}'
D:\game\metaeditor64.exe /compile:D:\game\ftmo\mt5\FtmoBridgeEA.mq5 ...
D:\game\metaeditor64.exe /compile:D:\game\ftmo\mt5\FtmoDataExporter.mq5 ...
git diff --check
```

## Exact verification results

```text
pytest                         PASS — 36 passed in 2.38s
ruff check                     PASS — All checks passed
compileall                     PASS
docker compose config --quiet  PASS — exit 0
Compose services               postgres, api, caddy, redis
LightGBM import                PASS — 4.7.0
XGBoost import                 PASS — 3.4.1
FtmoBridgeEA.mq5 compile       PASS — 0 errors, 0 warnings
FtmoDataExporter.mq5 compile   PASS — 0 errors, 0 warnings
git diff --check               PASS
```

## Not run / not claimed

- Docker images/containers were not built or started because the Docker Desktop Linux engine is unavailable (`dockerDesktopLinuxEngine` named pipe not found). Compose syntax itself did validate.
- No historical EURUSD dataset was supplied. Dataset building, walk-forward research, cost stress, event backtest reports, Monte Carlo reports and shadow parity reports were therefore not run.
- No LightGBM/XGBoost artifact was trained, no metric was fabricated, and no champion exists. With `ML_ENABLED=true`, missing/invalid champion inference fails closed. Use `ML_ENABLED=false` only for deterministic DRY_RUN/SHADOW research.
- No FTMO demo order was sent. Defaults remain `DRY_RUN`, `DEMO_ONLY=true`, `LIVE_TRADING=false`, `AUTO_PROMOTION=false`.
- The dated FTMO rule profile was implemented from the supplied V2 specification. Current official rules were not independently rechecked because no paid/funded promotion is being performed; that check remains mandatory immediately before any such manual promotion.
- HTTPS, real secrets, account allowlists, Redis availability, MT5-to-backend WebRequest, FTMO server/account detection, demo fills, SL/TP, sizing, close reports and outage behavior still require deployment validation.

No profitability, model quality, FTMO pass rate, backtest result or readiness for paid/funded trading is claimed.
