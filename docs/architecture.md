# Architecture

```text
Windows / MT5                         Linux / Docker
┌─────────────────────┐              ┌──────────────────────────┐
│ FtmoBridgeEA         │  HTTPS POST  │ FastAPI                  │
│ - account snapshot  ├─────────────►│ - indicators            │
│ - 250 H1/H4 bars    │              │ - deterministic setup   │
│ - spread/position   │◄─────────────┤ - optional AI filter    │
│ - broker lot sizing │ BUY/SELL/SKIP│ - absolute risk veto    │
│ - immediate SL/TP   │              │ - journal/idempotency   │
└──────────┬──────────┘              └────────────┬─────────────┘
           │ broker-side protection              │
           ▼                                     ▼
     FTMO demo / MT5                         PostgreSQL
```

## Decision order

1. Authenticate request, reject stale/replayed traffic, and return a stored response for duplicate candle keys.
2. Reject non-demo accounts, invalid symbols, existing positions, FTMO boundary proximity, and internal risk-limit breaches.
3. Calculate indicators locally and evaluate the deterministic H4/H1 setup.
4. If configured, let the AI extension allow or skip the candidate. AI failure always skips.
5. Persist the decision before returning it to MT5.
6. MT5 repeats final safety checks, calculates volume from live broker symbol properties, and submits one order with SL/TP.
7. MT5 reports the execution result. It never blindly retries an order.

The backend never receives an MT5 password and never returns a lot size. During an outage, no new order opens; existing broker-side SL/TP remains active.

