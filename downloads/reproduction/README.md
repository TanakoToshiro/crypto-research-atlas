# Reconstruct the public rules

This package adds source formulas to the 4,119-record documentary catalog. There are 117 study/family combinations, not 117 independent discoveries. Historical results remain unchanged.

- Every public record maps to a recipe in `algorithms.json` through `record-map.json`.
- `reference.py` contains source-derived signal helpers for the approved families, selected replay functions, constants and source masks. Names are flattened to avoid dependencies on the working project. Other families and registries are absent.
- `event_rules.py` contains explicit quote-event and depth-recovery formulas. These event studies do not produce an account balance.
- `run.py` reconstructs bar-close target weights for 2,995 records across hourly, continuous, independent, flow-positions, native-five and asset-transfer studies. It does not calculate the published equity metrics.
- `verification.json` distinguishes synthetic source parity, formula review and historical PnL reproduction. The latter is not claimed.

## Run a concrete example

Use Python 3.11+ from the repository root or the extracted source/reconstruction ZIP. Install the tested numeric versions: `python -m pip install -r reproduction/requirements.txt`.

Inspect the example record: `python reproduction/run.py --record R-f0bb584849a0`.

Create fictional input: `python reproduction/make_example.py --output example-bars.csv`.

Calculate its targets: `python reproduction/run.py --record R-f0bb584849a0 --input example-bars.csv --output example-targets.csv`.

Run the local contract checks: `python -m unittest discover -s reproduction -p "test_*.py"`.

The example is intentionally synthetic. Its output demonstrates mechanics and must not be compared with the historical account values on the site. Existing output files are never overwritten by these commands.

## Prepared CSV contract

One row per bar and symbol. Required columns are `timestamp,symbol,open,high,low,close,volume`, plus the fields read by the selected formula. `timestamp` is the UTC bar OPEN, with explicit `Z` or offset. Symbols use names such as `BNBUSDT`. Rows must be ordered within each symbol, unique, complete, aligned to the signal timeframe, with identical indexes across the required universe. The adapter rejects incomplete grids and does not invent missing bars.

| Study | Required universe | Bar interval |
| --- | --- | --- |
| hourly | BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT, DOGEUSDT | 1h |
| continuous, independent, flow-positions | BTCUSDT, ETHUSDT, SOLUSDT | 15m |
| native-five | BTCUSDT, ETHUSDT, SOLUSDT | 5m |
| asset-transfer | BNBUSDT, XRPUSDT, DOGEUSDT | 5m |

For `R-f0bb584849a0`, also supply `quote_volume,trades,taker_buy_quote_volume,average_trade_quote`. Quote fields are USDT; `trades` is the count, not the traded quantity. `average_trade_quote = quote_volume / trades`, undefined when the count is zero. Taker buy volume means buyer-initiated executed quote notional; it is not resting bid depth.

OI-dependent rules distinguish `sum_open_interest` (base position quantity in these original linear markets) and `sum_open_interest_value` (USDT value). `sum_taker_long_short_vol_ratio` is the original exchange metric. It is not replaced with the bar buy/sell ratio. `taker_imbalance = 2*taker_buy_quote_volume/quote_volume - 1`. Formulas, field selection, rolling minima and shifts are visible in each recipe; similarly named families in different studies can differ.

Missing source values must not be filled with economic zeros. A structurally valid CSV does not certify source completeness, correct side classification, freshness or availability. Rebuilding the original prepared panel is a separate task, and the original raw data and panel hashes are not bundled. Do not silently substitute another venue or resampled source and claim identical results.

## Exact example mechanics

`R-f0bb584849a0` is BNB, 5m, continuation, `z_window=2016`, `z=1.5`, `hold=12`.

- Compute `size = log1p(average_trade_quote)`.
- Compare the current size with the mean and sample standard deviation of PAST observations: shift by one bar, rolling window 2,016, minimum 1,008, standard deviation `ddof=1`. A zero standard deviation produces an unavailable score.
- Compute the signed pressure over the latest THREE completed 5m bars: `2*sum(taker_buy_quote_volume)/sum(quote_volume)-1`.
- If size z-score is at least 1.5, the event direction is the sign of that pressure; otherwise no new event. Reversal variants invert that direction.
- A nonzero event sets or switches direction and resets the hold timer to 12 bars, including the event bar. Another event can therefore prolong a position. A zero event lets the timer expire. `hold=12` does not force an exit exactly one hour after the first event when more events arrive.
- Suppress output while consecutive age is below 2,016 bars. This warm-up is independent of the z-score's 1,008-observation calculation minimum.
- Select BNB; other assets have zero target. The target becomes executable no earlier than the next 5m open. The signal CSV includes `earliest_entry_utc`, not a fill confirmation.

## Source references beyond the CSV adapter

The hourly HFT studies require prepared hourly states, completed five-minute children and source-specific usable masks. Their functions retain explicit frozen UTC grids; inspect the constants before using them on a new range. `hft-gates` first calculates the base holding state and admits only actual episode starts. A gate turning true midway cannot rescue an earlier rejected episode.

The zero-commission studies include signal and replay functions. Their input unit named `volume` is quote notional, whereas the ordinary OHLCV `volume` field above is base quantity. Replay entry is delayed by `1+lag` observed buckets. Stops and takes request a later exit after a completed bucket; an OHLC touch is not a fill. For seconds, empty execution buckets are removed and duration counts observed buckets. Use the record's measured cost and latency scenario.

The best-quote control is sampled only when absolute OFI reaches one, just like OFI itself. It is not an unrestricted static-imbalance rule. Event windows overlap; mean `net_bps` is not an account return.

The depth-recovery study uses a threshold calibrated on the first seven days of the same month. Those calibration days are retrospective. Both book studies also exclude intervals using full-window quality checks. These are sample filters for an event study, not evidence that a live rule knew future data quality. The complete sequence-aware raw-L2 reconstruction adapter is outside this package.

## Verification and limits

Verification uses deterministic synthetic inputs and direct comparisons with recovered implementations. Representative first/last parameter configurations cover all 72 bar study/family combinations. All published hourly event definitions, gates and zero-commission signals are compared. Best-quote helper output is compared with the archived event function. Depth-recovery formulas received source review; a complete raw-book replay was not rerun.

This does not certify the old source version as economically correct, reproduce archived PnL, verify original market timestamps, or establish profitability. Frozen historical results are documentary evidence with their stated assumptions. Full reproduction needs the original market panels, their timing and masks, exact ledger version, episode boundaries, warm-up, leverage and cost/funding configuration. The included hourly ledger is a reference implementation, with proxy risk assumptions, not a live execution system.

Use the source ZIP for an AI agent: ask it to open the record, follow its recipe and dependencies, state missing inputs, and distinguish signal reconstruction from a historical PnL rerun. Do not ask it to invent a formula from the metric table.
