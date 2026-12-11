# One-server FTMO demo research deployment

This deployment runs the Python API, PostgreSQL, Redis and CPU training in Docker;
MT5 runs as `ftmodeploy` under Wine on display `:99`. Windows Python/MetaTrader5
bindings are not required. XAUUSD, USDJPY and EURUSD have separate datasets and
model registries, but share a maximum of **one open position / 0.20% account risk**.

## Safety and scope

- Initial state is **DRY_RUN**, `ExecutionEnabled=false`, MT5 automated orders disabled.
- Login must be the explicit allowlisted FTMO demo account. No paid evaluation or
  funded execution is supported by the deployment.
- Collection and retraining are automatic. Training does **not** promote a
  candidate, change execution mode, or demonstrate a profitable strategy.
- Short ATR targets are a research hypothesis. Spread, commission, slippage,
  bid/ask barrier ordering and swap can erase small gross profits.
- Candidate reports identify missing validation. Do not replace their evidence
  with invented JSON flags. Walk-forward, portfolio risk replay and forward
  shadow/demo observation require actual evidence before order activation.
- A news-calendar failure, missing model, unknown broker timezone, stale quote,
  account mismatch, Redis failure or unresolved position must block new orders.
- The server also hosts other workloads. The trainer is capped at 8 CPUs / 24 GiB,
  sequential across symbols, with 6-hour checks and unchanged-input suppression.

## Access from Windows PowerShell

Keep this command running in its own window (the blank output is normal):

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 5900:127.0.0.1:5900 -i "$env:USERPROFILE\.ssh\ftmo_vps_ed25519" ftmodeploy@160.250.65.22
```

Connect TigerVNC Viewer to `127.0.0.1::5900`. It does not require a paid VNC cloud
subscription. VNC is bound only to loopback. Closing Viewer/tunnel does not stop
MT5, the API, or training.

## Check on Ubuntu (SSH shell, not Windows PowerShell)

```bash
cd /opt/ftmo
docker compose ps
curl -fsS http://127.0.0.1:8000/health
systemctl is-active ftmo-display ftmo-desktop ftmo-vnc ftmo-mt5
systemctl list-timers 'ftmo-*'
python3 scripts/host_health.py
python3 scripts/status.py
less reports/host-health.json
less reports/auto_train/status.json
docker compose logs --tail=50 auto-trainer
```

`/health` only means the API responds. Authenticated `/v1/readiness` lists actual
model, data, calendar, account and execution blockers. Local host-health reads the
secret from `.env` without echoing it into the terminal or command history.

## MT5 files and clocks

Terminal data folder (portable mode):
`/home/ftmodeploy/.mt5/drive_c/MT5`.

Install `FtmoBridgeEA.ex5` and its source/include together under `MQL5/Experts`.
The saved `FTMO-DEMO` chart profile attaches one master EA to EURUSD M15; it scans
all three symbols. The service starts normal portable mode with
`/profile:FTMO-DEMO`, not a permanent `/config` override: custom startup settings
are read-only and changes made in MT5's Options dialog may not persist.
`config/mt5-startup.ini` is only a bootstrap template. Load the private
`MQL5/Presets/ftmo-demo.set` into the EA and save the profile. Secrets must remain
outside this repository, including the saved chart's EA parameters.
MT5 WebRequest must allow `http://127.0.0.1:8000`. Keep both the global Algo Trading
permission and the EA's Allow Algo Trading unchecked during research.

History is exported into the MT5 Common Files `ftmo_history` folder, mounted
read-only into the trainer as `/workspace/data/mt5-inbox`. Raw broker wall-clock
timestamps must be kept unchanged. Each CSV has a timezone/contract manifest.
`UNCONFIRMED` prevents training until the operator checks the broker's actual
clock regime. FTMO's historical US-DST-based GMT+2/+3 convention is represented
by `FTMO_NY_CLOSE`; it must not be confused with European DST or UTC.

Do not count weekend inactivity as a failed connection. A Saturday installation
can download history, but cannot demonstrate execution on fresh market quotes.

## Restart / stop

```bash
sudo systemctl restart ftmo-mt5
docker compose restart api
```

Keep backend pause controls and broker-side protective SL/TP available when demo
orders are eventually enabled. Stopping MT5 does not close positions or cancel
broker orders and removes terminal-managed exit logic; inspect positions first.
Do not use `docker compose down -v` (it destroys database volumes).

## Backups and credentials

`ftmo-backup.timer` creates daily, private local database/runtime backups under
`/opt/ftmo/backups`; it validates gzip and records checksums. They are **not
off-server disaster recovery**, and full restore/reboot tests remain distinct
from simply enabling services. No automatic backup deletion is configured; the
health report warns below 20 GiB free space.

`mt5-private-settings.tar.gz` contains private terminal settings and chart/preset
secrets. Protect it as strictly as `.env`; it is not a guarantee that broker login
credentials can be restored on another Wine installation. Test database restore
without touching the production database using:

```bash
bash scripts/test_backup_restore.sh /opt/ftmo/backups/EXACT_BACKUP_STAMP/database.sql.gz
```

The restore test uses a network-isolated, disposable PostgreSQL container and
removes that temporary instance afterwards. Replace `EXACT_BACKUP_STAMP` with an
existing backup folder; never pass the production database directory.

Execution attempt IDs, queued reports and close-reconciliation state are saved in
`mt5-execution-state.tar.gz`; terminal global variables are included in the private
settings archive. A future restore must reconcile these with broker positions and
database state before enabling orders. A running-system backup is not an atomic
snapshot across MT5, the broker and PostgreSQL.

Root and demo credentials shared in chat must be rotated after handover. Root
access rules are not changed by the installer. API/HMAC secrets can be rotated
using the provided server-runtime/preset scripts while execution is disabled;
both API and EA must then reload matching values. Never paste `.env`, presets,
account password files or complete credential-bearing logs into support chats.
