# Operations

## Deploy

Create `.env`, use a secret of at least 32 random bytes, set a real HTTPS domain, then run `docker compose up -d --build`. PostgreSQL has no host port mapping. Caddy exposes 80/443; the API's port 8000 binding is loopback-only for local health checks.

Useful commands:

```bash
docker compose ps
docker compose logs -f api
curl https://your-domain/health
make backup
```

Permit only ports 22, 80, and 443 at the host firewall. Prefer SSH keys, fail2ban, restricted `.env` permissions, regular secret rotation, and encrypted off-host backups.

## Failure policy

- API/auth/database/model failure: no new trade.
- Redis failure in an auto mode: no new trade. DRY_RUN and SHADOW remain available for diagnosis.
- Missing/stale Standard-funded news data: no new trade.
- Duplicate M15 event: return the original persisted response.
- EA restart: the closed-candle key prevents duplicate execution requests; MT5 also checks open positions.
- Existing position during backend outage: broker-side SL/TP remains active.
- Never change `LIVE_TRADING` or promote an account automatically.

The authenticated `/v1/dashboard` endpoint exposes strategy, champion score, execution mode, locks, and EA heartbeat state. Admin operations use the distinct `X-Admin-Secret`:

```bash
curl -H "X-Admin-Secret: ..." https://your-domain/v2/admin/status
curl -X POST -H "X-Admin-Secret: ..." -H "Content-Type: application/json" \
  -d '{"reason":"operator maintenance window"}' https://your-domain/v2/admin/pause
curl -X POST -H "X-Admin-Secret: ..." https://your-domain/v2/admin/resume
```

There is deliberately no admin BUY/SELL endpoint. Alert on API/EA heartbeat, system locks, drawdown, model/data staleness, schema/hash mismatch, duplicate attempts and execution quality. Alerts never place orders.

For an existing PostgreSQL volume, apply `backend/migrations/002_v2_ml.sql` before starting V2. Back up the database and `models/registry.json` plus champion metadata/artifact together; never back up `.env` into the repository.
