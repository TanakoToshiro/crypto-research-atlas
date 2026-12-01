# Reconstruct a rule

The catalog now includes source formulas for all 4,119 public records: 117 study/family combinations. The 2,995 bar-based records also have an offline CSV adapter. These counts describe configurations and coverage, not profitable systems.

## Where to look on a record page

- **Rules, code and reconstruction:** input contract, execution timing, limitations and the actual formula with helper functions.
- **Definition parameters:** the exact settings inserted into that formula; warm-up is shown separately.
- **Measured scenarios:** saved outputs. All values contains results, not the algorithm.
- **Download recipe JSON:** the record, its source formulas and reconstruction metadata together.

Download the source or reconstruction package from Materials. Read `reproduction/README.md`; it contains the data schema, tested dependency versions, commands and known limits.

## Try the BNB example

From the extracted package root, install `python -m pip install -r reproduction/requirements.txt` with Python 3.11+.

Inspect: `python reproduction/run.py --record R-f0bb584849a0`.

Generate fictional input: `python reproduction/make_example.py --output example-bars.csv`.

Calculate signals: `python reproduction/run.py --record R-f0bb584849a0 --input example-bars.csv --output example-targets.csv`.

These are synthetic bars for learning the interface. Supply your own correctly prepared data to examine market signals. Targets are emitted at bar close; the output marks the earliest subsequent base entry. It does not produce the account metrics on the site.

## Read the result correctly

For this example, the trigger is an abnormally large average trade, compared with past observations only. Direction comes from buy/sell pressure over the last three 5m bars. A new event resets or switches a 12-bar hold. The 2,016-bar warm-up is separate from the calculation's minimum history. Exact shifts, sample standard deviation, missing-value handling and helpers are available in the code.

Source parity was tested on synthetic inputs. Full historical equity reproduction remains unverified: the original market panels and complete frozen execution environments are absent. An implementation reference makes a rule inspectable; it does not turn an unsuccessful experiment into a successful strategy.

## Event-study limits

The book studies measure event reactions in basis points, not balance growth. The depth-recovery threshold uses the first seven days of the same month, including retrospective calibration for those days. Full-window quality exclusions also look beyond the decision when defining the analyzed sample. These qualifications are now explicit in their cards. Their formulas should not be mistaken for a causal live trading backtest.
