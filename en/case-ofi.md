# SOL best-quote order flow

## Question and data

Do changes in best bid/ask size add more than static imbalance? Binance SOL, 13–15 November 2026, with 5,419,071 reconstructed book states. About 5.21 million updates change size while best prices stay unchanged.

Best-bid and best-ask contributions over the preceding five seconds account for changes of level price. A higher bid contributes its new size, a lower bid subtracts the previous size, and an unchanged price contributes the size difference. Ask contributions have the opposite sign. The sum is normalized by current average best-quote size.

When the absolute normalized score reaches one, enter in its direction a second later. Hold for 5/15/30 seconds. The control uses static imbalance at identical times. Buys enter at ask and sells at bid; exits cross the other side. Commission is 0.05% per side. The formula follows OFI as defined by [Cont, Kukanov and Stoikov](https://arxiv.org/abs/1011.6402); their findings are not treated as proof of our forecast.

| Rule | Hold / s | N | Mid / bp | Net / bp |
| --- | --- | --- | --- | --- |
| imbalance | 5 | 40271 | +0.16 | -11.17 |
| imbalance | 15 | 40271 | +0.16 | -11.18 |
| imbalance | 30 | 40271 | +0.13 | -11.21 |
| ofi | 5 | 40271 | +0.04 | -11.29 |
| ofi | 15 | 40271 | +0.11 | -11.22 |
| ofi | 30 | 40271 | +0.06 | -11.28 |

[All six comparisons CSV](../evidence/best-quote-flow.csv)

## Finding

Subsequent OFI-direction mid movement is less than 0.12 bp on average and trails the static control. After-cost results are negative. Removing commission does not turn positive mid movement into net profit: crossing bid/ask still has a cost.

Each horizon has 40,271 windows. Longer outcomes overlap, and there are only three independent calendar days. This tests one simple rule on a short interval, not every model, book level or regime. Queue position, large-order execution and market impact were not modeled.
