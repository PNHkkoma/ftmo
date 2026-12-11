# Manual V2 promotion checklist

Do not fund a Challenge merely because the software runs.

- All unit/integration tests and container smoke tests pass.
- Cost-aware walk-forward testing uses 12-month train, 3-month validation, and 3-month test windows without shuffling.
- Dataset quality/hash report exists and the chronological train/validation/test partitions contain both classes.
- At least 300 historical candidates have positive out-of-sample expectancy after spread, commission, swap, and slippage.
- LightGBM adds value over deterministic V2; challenger disagreement, calibration, Brier score, and log loss are acceptable.
- Drawdown, losing streak, parameter sensitivity, and FTMO breach simulation are acceptable.
- Multiple independent FTMO Free Trials complete without an FTMO or internal risk breach.
- Demo fills, spread, and slippage remain reasonably close to backtest assumptions.
- Current official FTMO rules and Swing availability are manually rechecked.
- Strategy and risk versions remain unchanged during the promotion decision.

Mode transitions must be adjacent and recorded by `scripts/promote_execution_mode.py`. Model and account-mode promotion are separate human operations. Re-check current official FTMO rules immediately before paid/funded promotion. No endpoint or trainer may perform either promotion automatically.
