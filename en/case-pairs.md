# Zero-commission pairs

## Hypothesis

The strong relationship between BTC, ETH and SOL might allow trading temporary pair divergence with limited exposure to the overall market direction.

## Tested rules

Forty-eight definitions: ETH/BTC, SOL/BTC and SOL/ETH; divergence reversal or continuation, catch-up and flow confirmation; 3/10-minute windows; equal notionals or a hedge based on past sensitivity. Combined gross of both legs is at most 1x with 1,000 USDT initial equity. Quantities are fixed until exit.

Beta uses the previous day of minute returns, shifted by one minute and clipped to 0.25–3. It requires 720 observations and correlation above 0.2. Divergence normalization uses the preceding 240 minutes. A 1 USDT take-profit, 2 USDT stop and 5/15-minute timeout generate exit signals; they do not guarantee fill prices.

First period: 21 June–21 July 2026. Six selected definitions were transferred unchanged to 21 July–21 August. Commission is zero, while the extra allowance per side of each leg is 0.05/0.25/0.5 bp. The delay scenario adds a minute to the baseline full-minute delay. Funding is included using a settlement-price proxy.

## Finding

In the first month, 26/48 were positive at 0.05 bp; none were positive at 0.25 or 0.5. All six selected definitions lost money in the second month even at 0.05. None qualified for the planned long transfer; this is not a result from the untested 304 days.

| Definition | 31d / 0.05 bp | 31d / 0.25 bp |
| --- | --- | --- |
| pair_ETH_BTC_leader_catchup_n10_dollar | 991.96 | 969.90 |
| pair_ETH_BTC_leader_catchup_n10_beta | 992.52 | 969.41 |
| pair_ETH_BTC_flow_catchup_n10_dollar | 989.70 | 962.49 |
| pair_ETH_BTC_flow_catchup_n10_beta | 995.63 | 967.13 |
| pair_SOL_ETH_flow_catchup_n10_dollar | 999.08 | 973.19 |
| pair_SOL_ETH_flow_catchup_n10_beta | 998.80 | 975.92 |

[All 216 scenarios CSV](../evidence/pairs-scenarios.csv) · [48 definitions JSON](../evidence/pairs-definitions.json) · [Return lags CSV](../evidence/pairs-lags.csv)

BTC/ETH minute-return correlations were 0.869 and 0.822; BTC/SOL correlations were 0.803 and 0.725. Strong simultaneous correlation did not establish useful minute-scale leadership by BTC in these periods.

## Execution limits

Both legs are assumed to execute on the same minute boundary. Sequential orders, queue position, partial fills and actual bid/ask execution were not reconstructed. Liquidation is approximate; the two legs' OHLC extremes need not occur at the same instant. The negative finding applies to these rules and does not prove all pair trading impossible.
