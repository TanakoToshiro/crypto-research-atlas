"""Create fictional 5m data to exercise the adapter; this is not market evidence."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd


def example():
    rng = np.random.default_rng(4119)
    index = pd.date_range('2026-01-01', periods=2304, freq='5min', tz='UTC')
    frames = []
    for symbol, price in (('BNBUSDT',600.),('XRPUSDT',2.),('DOGEUSDT',.2)):
        close = price*np.exp(np.cumsum(rng.normal(0,.001,len(index))))
        opening = np.r_[close[0],close[:-1]]
        volume = rng.lognormal(6,1,len(index))
        quote = volume*close
        trades = rng.integers(10,300,len(index))
        frames.append(pd.DataFrame({'timestamp':index, 'symbol':symbol,
            'open':opening,'high':np.maximum(opening,close)*1.001,
            'low':np.minimum(opening,close)*.999,'close':close,'volume':volume,
            'quote_volume':quote,'trades':trades,
            'taker_buy_quote_volume':quote*rng.uniform(.1,.9,len(index)),
            'average_trade_quote':quote/trades}))
    return pd.concat(frames,ignore_index=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    path=Path(args.output)
    if path.exists():raise FileExistsError('Choose a new output file')
    example().to_csv(path,index=False)
    print('Wrote fictional adapter input; do not compare it with historical account results.')
