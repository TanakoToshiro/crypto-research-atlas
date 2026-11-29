# Order book after a large burst

## Hypotheses

Following aggressive trade flow and depth depletion, test a reversal after depth recovery and price stalling, or continuation when depth remains weak and trade flow persists.

SOL calibration: 1–7 September; tests: 8–30 September and 2–31 October 2026. BTC/ETH calibration: 2–8 October; test: 9–31 October. There were 9,236 eligible bursts; 6,427 met the extra depth-loss and price-movement conditions.

## Rule

One-second signed aggressive notional must represent at least 80% of total notional and reach the calibration week's 99.5th percentile. Candidates are separated by 360 seconds. In a fixed 10 bp band around the initial mid, attacked-side depth must fall at least 30% and price move at least 1 bp with the flow in the first two seconds.

Recovery restores at least 70% of lost depth; weak recovery restores at most 30%. Decisions occur after 5/15/30 seconds and entry one second later. Holding periods are 5/15/30/60/300 seconds. Book updates use availability time; exchange-time trades receive an extra second of delay. Entry and exit cross the quoted spread; commission is 0.05% per side.

## Primary window

Decision after 15 seconds, holding for 30 seconds. Mid movement is signed in the direction of the tested position. All eight primary net means are negative; intervals for average directional movement include zero.

| Month | Asset | Rule | N | Mid / bp | Net / bp |
| --- | --- | --- | --- | --- | --- |
| 2026-09 | SOLUSDT | recovery_reversal | 299 | +0.42 | -10.47 |
| 2026-09 | SOLUSDT | weak_depth_continuation | 284 | +0.33 | -10.57 |
| 2026-10 | BTCUSDT | recovery_reversal | 105 | +0.21 | -9.80 |
| 2026-10 | BTCUSDT | weak_depth_continuation | 226 | +0.27 | -9.74 |
| 2026-10 | ETHUSDT | recovery_reversal | 207 | +0.57 | -9.48 |
| 2026-10 | ETHUSDT | weak_depth_continuation | 227 | -0.29 | -10.33 |
| 2026-10 | SOLUSDT | recovery_reversal | 312 | +0.04 | -10.90 |
| 2026-10 | SOLUSDT | weak_depth_continuation | 293 | +0.21 | -10.72 |

[Eight primary rows CSV](../evidence/recovery-primary.csv)

By the recovery decision, SOL had already retraced about 6.27 and 5.89 bp from its initial extreme. The subsequent +0.42 and +0.04 bp rebounds were too small. Observing the mechanism does not make the preceding move available to a future trade.

Neither rule produced a positive after-cost mean across the tested timing grid, including separate trade directions. The published table contains the primary window only; its eight rows are not the full experiment grid.

## Limits

Aggregate depth loss combines executions and withdrawals. The exact origin of every level change is unknown. Size beyond the best quote is not modeled. Recovery speed sampled at fixed checkpoints does not establish the exact first threshold crossing between them.
