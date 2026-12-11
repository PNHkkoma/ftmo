# Setup status — 2026-08-25

## Refactor result

The repository now has one supported runtime path: `backend/app` as the Linux brain and `mt5/FtmoBridgeEA.mq5` as the Windows execution bridge.

Removed completely:

- old `src/` prediction dashboard and static UI;
- Telegram scheduler and notification integration;
- hardcoded AI adviser prompt;
- Python `MetaTrader5` connector and direct-order API;
- root compatibility entrypoints and duplicate requirements file;
- one-off MT5 debug/history scripts;
- committed Python bytecode, editor placeholder, local database, compiler output, and cache artifacts;
- unused Redis and empty worker service;
- unused V2 triple-barrier placeholder.

## Retained and tightened

- Demo-only `EURUSD` signal API with configuration invariants.
- H4/H1 deterministic strategy and configurable ATR-based SL/TP distances.
- FTMO guardian, internal risk limits, 24-hour losing-streak cooldown, trade frequency limits, and broker-property lot sizing.
- Prompt-free AI dependency boundary. AI can only allow/skip and fails closed when enabled without an evaluator.
- Auth, replay timestamp checks, persistent candle idempotency, and signal rate limiting.
- PostgreSQL journal with a real initialization migration.
- MT5 open/close execution reporting correlated by stable position identifier across EA restarts.
- Net `pnl_r` calculation including opening and closing commissions.
- Docker Compose with only API, PostgreSQL, and Caddy. Database ports remain private; API port 8000 is loopback-only.
- Cost-aware backtest reporting and 12/3/3 walk-forward utilities.

## Verification

```text
python -m pytest -q backend/tests       PASS — 18 passed
python -m ruff check backend backtest  PASS
python -m compileall -q ...            PASS
docker compose config --quiet          PASS
GET http://127.0.0.1:8000/health       PASS
MetaEditor compile FtmoBridgeEA.mq5    PASS — 0 errors, 0 warnings
git diff --check                       PASS
```

The generated `.ex5`, compiler log, local SQLite database, and caches were removed after verification and are ignored by Git.

## External verification still required

Docker containers were not started because the Docker Desktop Linux engine is not running on this workstation. Start Docker Desktop or deploy to Linux, create `.env` with non-placeholder secrets, then run:

```bash
docker compose up -d --build
scripts/smoke_test.sh
```

After that, attach the freshly compiled EA to `EURUSD` on an FTMO demo account with `ExecutionEnabled=false`. Validate dry-run, one real demo fill, SL/TP, volume risk, duplicate protection, closure reporting, and backend-outage behavior before leaving demo mode. No historical dataset was supplied, so no profitability or backtest result is claimed.
