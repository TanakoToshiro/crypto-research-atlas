# Trading hypothesis research

A public research archive by TanakoToshiro. Selected negative findings, robustness checks and errors that can make a backtest look more convincing than it is.

**The published studies did not confirm a consistently profitable system.** This conclusion applies to specific rules, data and criteria. It does not establish that profitable trading is impossible.

## What you can learn

- How an initial gain disappears on another year or month.
- Why removing commission does not remove execution costs.
- Why configurations are not independent hypotheses.
- How to distinguish an observed price response from an available future move.
- Which causality and data checks should precede profit rankings.

## Five published studies

| Study | Coverage | Finding within the tested scope |
| --- | --- | --- |
| [Broad intraday screen](case-intraday.md) | 3,201 definitions; 405 comparable test pairs | No confirmation under the applied criteria |
| [Hourly systems](case-hourly.md) | 1,500 definitions; 8 previous-year transfers | All eight rejected by the final gate |
| [Zero-commission pairs](case-pairs.md) | 48 definitions; 6 unchanged transfers | None of the six positive in both months even with the smallest allowance |
| [Book recovery after a burst](case-recovery.md) | 9,236 eligible bursts | Tested reversal and continuation did not cover costs |
| [Best-quote order flow](case-ofi.md) | 3 days; 40,271 windows | Simple rule did not improve on the control |

Counts from different rows must not be summed as independent strategies. The studies differ in timing, criteria and execution detail.

## Reading order

Start with the [findings](findings.md), then a study and its evidence tables. [Methods](methods.md) explains statistical interpretation, [data](data.md) describes reconstruction limits, and [release scope](scope.md) defines publication boundaries.

Public edition dated 29 November 2026. This is a selected part of a broader research effort, not a complete inventory. Materials outside this edition are not named or described.

## Individual catalog

This edition contains 4119 individual records from 15 studies, 88 families and 18939 measurements. Every record includes its definition, parameters, tested scenarios and status. [Systems CSV](../catalog/systems.csv) · [All measurements CSV](../catalog/results.csv) · [Complete records JSONL](../catalog/records.jsonl).

Counts in historical overview documents describe the original stage and can exceed the public subset. The catalog includes the full selection approved for this edition, not the entire working research environment.

## Inspect or reconstruct a rule

Open any catalog record for source formulas and helper functions. Start with the [reconstruction guide](reproduce.md) to run the BNB example and understand which inputs and validation are still required.
