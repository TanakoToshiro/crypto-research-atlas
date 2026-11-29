# Testing 1,500 hourly systems

## Question

Is a successful latest year enough to choose a standalone hourly strategy?

## Funnel

Ten batches of 150 definitions. There are 1,500 unique names and 1,494 unique target paths; six definitions were exact duplicates. Forty-five base finalists received full hourly stress tests and fixed-contract risk replay on 5m data. Eight survived latest-year stress and were transferred unchanged to the previous year.

Each path starts with 1,000 USDT: gross at most 1x, one instrument, 24/7, no withdrawals or forced daily close. Signals use completed hours; entry is no earlier than the next hour. Equity below 500 is a danger label; liquidation or nonpositive equity is terminal. Double costs and a total entry delay of 2h are separate scenarios. Leverage was not increased after screening.

## Eight finalist transfers

None passed the final gate. H01–H08 are identifiers local to this public table. Values are the lowest continuous-path result across the applied stresses, not an average profit or an ideal individual trade.

| ID | Asset | Rule | Latest year | Previous year | Gate |
| --- | --- | --- | --- | --- | --- |
| H01 | XRP | Position imbalance | 1126.2 | 606.1 | Rejected |
| H02 | ETH | Failed range break | 1015.4 | 726.4 | Rejected |
| H03 | SOL | Failed range break | 1073.3 | 629.5 | Rejected |
| H04 | ETH | Calendar rule | 1058.2 | 880.1 | Rejected |
| H05 | BTC | Cross-asset dispersion reversal | 1085.7 | 904.5 | Rejected |
| H06 | XRP | Moving-average fade | 1156.1 | 444.2 | Rejected |
| H07 | ETH | Previous-day flow | 1215.8 | 770.3 | Rejected |
| H08 | SOL | Previous-day position change | 1010.2 | 1015.2 | Rejected |

[Eight transfers CSV](../evidence/hourly-transfers.csv) · [Funnel JSON](../evidence/hourly-funnel.json)

H08 has a positive previous-year continuous result, but its 5m stress-episode median of 998.2 and success-frequency floor near 41.7% failed the criterion. One positive measure does not make the whole test a pass.

The work saved 57,780 latest-year and 10,272 previous-year 5m fresh-start risk paths. These are calculated paths, not independent market years. The 0/8 result applies to the transferred finalists; the other 1,492 are not claimed to have been tested on the previous year.

## Limits

The history had already participated in research. A 5m adverse proxy cannot reproduce the exact mark sequence or actual margin liquidation. Original market panels and an executable trading engine are outside this documentary release.
