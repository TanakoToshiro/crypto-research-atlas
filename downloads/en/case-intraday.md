# Broad intraday screen

## Question

Does a positive result from short-horizon trading rules repeat across separate selection, validation and test periods with costs and delays?

## Coverage and protocol

The published aggregate covers nine waves: 3,201 definitions, 1,844 risk systems and 701 full stress profiles. BTC, ETH and SOL, with BNB, XRP and DOGE in some transfers. Signals use 5m/15m intervals and fresh-start 1d/7d/30d episodes. Overnight positions are allowed; midnight does not force an exit. Some waves span three complete years; there is no single multiyear microstructure interval shared by every row.

Inputs included price movement, range location, trade flow and published position statistics. Six comparable waves also received a success-frequency test on nonoverlapping episodes. It measures the frequency of positive episodes, not the magnitude of total profit.

## Finding

Among 405 comparable system/horizon pairs, none had sequentially positive validation and test stress profiles. Even before multiple-testing adjustment, no pair reached p < 0.05 in this sign-test. BH and BY also found no confirmations. The result was unchanged across 30 family units.

| ID | Wave | Definitions | Risk | Stress | Pass |
| --- | --- | --- | --- | --- | --- |
| W01 | Continuous 15m | 519 | 343 | 127 | 0 |
| W02 | Independent 15m | 332 | 252 | 49 | 0 |
| W03 | Flow and position statistics | 560 | 287 | 43 | 0 |
| W04 | Position statistics across years | 96 | 96 | 96 | 0 |
| W05 | Position-statistic variations | 192 | 156 | 156 | 0 |
| W06 | Causal sizing | 40 | 40 | 40 | 0 |
| W07 | Native 5m | 632 | 152 | 42 | 0 |
| W08 | Cross-timeframe gates | 78 | 140 | 45 | 0 |
| W09 | Asset transfer | 752 | 378 | 103 | 0 |

[Wave table CSV](../evidence/intraday-waves.csv)

## Limits

Definitions are related. Later families were formulated after inspecting the historical data. A short 30d evaluation often contains just three nonoverlapping monthly episodes. Rolling windows must not be treated as independent observations; the negative result cannot be attributed only to a strict statistical correction.

Zero qualifications do not prove that every future rule in these classes loses money. The public table describes the funnel and outcomes; it is not a complete parameter registry or executable trading engine.
