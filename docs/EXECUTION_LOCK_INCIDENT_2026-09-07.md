# BTCUSD execution-lock incident — 7 September 2026

## What happened

At 03:15 UTC on 6 September the backend authorised a BTCUSD `BUY`, but the MT5
EA logged `REJECT ACCOUNT_ENTRY_LOCK`. The terminal had retained its local
account-entry lock after the earlier broker `DONE` response whose deal ID was
available only later. The backend correctly retained its Redis account lease
because it had no broker report proving that it was safe to release it. Later
valid candidates therefore became `ACCOUNT_EXECUTION_RESERVED`.

No second broker order was sent during this condition.

## Resolution

- Reconciled the account: no MT5 position or pending order, no pending entry or
  report queue, and no backend order for the stale authorised signal.
- Deleted only that exact, reconciled Redis lease.
- Rebuilt the EA. Its existing broker-deal reconciliation remains the normal
  release path; a new `ReviewedEntryLockRecovery` input permits a one-time,
  explicit recovery only when positions, pending orders and the pending-entry
  queue are all empty.
- Started once with that input enabled, verified the EA log entry
  `REVIEWED_ENTRY_LOCK_RELEASED`, then restarted with the input set to `false`.
- Added the dashboard's **Auto execution control** panel. It reports backend
  mode, MT5/Algo/EA switches, the current account lease and the most recent
  authorised signal. An expired authorised signal with no EA/broker report is
  shown as `EXPIRED_WITHOUT_EA_REPORT` rather than being mistaken for a normal
  strategy skip.

## Current safeguards

The bot remains demo-only, BTCUSD rule-only, one account-wide position, with
the existing fee-inclusive planned $10 BTC risk cap and 60-minute cooldown.
The one-shot recovery is disabled. A future unresolved fill still fails closed
and retains its locks until it is reconciled; this change does not silently
release a lock after a timeout.
