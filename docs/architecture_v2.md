# V2 architecture and safety boundaries

V1 remains available when a signal request contains only H1/H4 bars. Supplying closed M15 bars selects V2: session and account risk checks, canonical features, H4 regime, H1 setup, M15 timing, champion/challenger score, EV gate, model/news health, then a signed response.

The same feature functions are imported by dataset construction and live inference. A bar is usable only when `open_time + timeframe <= decision_time`; future or unclosed bars fail closed. Triple-barrier labels choose LOSS if TP and SL occur in the same bar.

LightGBM and XGBoost run on CPU. The API loads only an immutable champion whose SHA-256 hash and feature schema match metadata. Training is an explicit separate process with 12 threads and a 16 GB container memory cap, leaving headroom on a 32 GB physical server for PostgreSQL, Redis, API, MT5/Wine or host services, and the OS.

Execution has two independent guardians. The backend checks account/stage/mode allowlisting, internal and FTMO buffers, sessions/news, locks, model health, spread, one-position state, frequency and loss cooldown. MT5 separately checks demo/account/mode, positions and pending orders, spread, daily/total equity, broker sizing properties, the 0.25% hard cap, expiry, idempotency, and HMAC.

`DRY_RUN` and `SHADOW` never set `execute_allowed`. Auto modes require Redis availability when configured, and any persistent `risk_locks` record fails closed. There is no API that accepts a direction and places an arbitrary trade.

The V2 database migration is [002_v2_ml.sql](../backend/migrations/002_v2_ml.sql). Existing PostgreSQL volumes must apply this migration manually; Docker initialization scripts only run for a new empty database.
