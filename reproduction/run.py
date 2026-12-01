"""Offline signal reconstruction for the public bar-based records. No network or orders."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import reference as ref

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED = ('hourly', 'continuous', 'independent', 'flow-positions', 'native-five', 'asset-transfer')
CORE3 = ('BTCUSDT', 'ETHUSDT', 'SOLUSDT')
CORE6 = CORE3 + ('BNBUSDT', 'XRPUSDT', 'DOGEUSDT')
EXT3 = ('BNBUSDT', 'XRPUSDT', 'DOGEUSDT')


def load_record(identifier):
    with (ROOT / 'catalog/records.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            record = json.loads(line)
            if record['id'] == identifier:
                metadata = json.loads((ROOT / 'reproduction/record-map.json').read_text(encoding='utf-8'))
                return record, metadata[identifier]
    raise ValueError('Unknown public record: ' + identifier)


def universe(record):
    return EXT3 if record['study'] == 'asset-transfer' else CORE6 if record['study'] == 'hourly' else CORE3


def load_csv(path, record):
    data = pd.read_csv(path)
    mandatory = {'timestamp', 'symbol', 'open', 'high', 'low', 'close', 'volume'}
    if not mandatory.issubset(data.columns):
        raise ValueError('Missing CSV columns: ' + ', '.join(sorted(mandatory-set(data.columns))))
    if not data.timestamp.astype(str).str.contains(r'(?:Z|[+-][0-9]{2}:[0-9]{2})$', regex=True).all():
        raise ValueError('Timestamps must include an explicit UTC offset or Z')
    data['timestamp'] = pd.to_datetime(data.timestamp, utc=True)
    if data.duplicated(['timestamp', 'symbol']).any():
        raise ValueError('Duplicate timestamp/symbol rows')
    frames = {}
    for symbol in universe(record):
        frame = data.loc[data.symbol.eq(symbol)].drop(columns='symbol').set_index('timestamp')
        if frame.empty or not frame.index.is_monotonic_increasing:
            raise ValueError('Missing or unsorted symbol: ' + symbol)
        if not frame.index.is_unique:
            raise ValueError('Repeated timestamps: ' + symbol)
        if frames and not frame.index.equals(next(iter(frames.values())).index):
            raise ValueError('Every required symbol must have exactly the same timestamp index')
        interval = pd.Timedelta(record['timeframe'].replace('m', 'min'))
        if not frame.index.to_series().diff().iloc[1:].eq(interval).all():
            raise ValueError('Incomplete bar grid: ' + symbol)
        if not (frame.index.as_unit('ns').asi8 % interval.value == 0).all():
            raise ValueError('Bars must be aligned to UTC interval opens')
        numeric = frame[['open','high','low','close','volume']].to_numpy(float)
        if not np.isfinite(numeric).all() or (numeric[:,:4] <= 0).any() or (numeric[:,4] < 0).any():
            raise ValueError('Invalid OHLCV values: ' + symbol)
        if (frame.high < frame[['open','close','low']].max(axis=1)).any() or (frame.low > frame[['open','close','high']].min(axis=1)).any():
            raise ValueError('Inconsistent OHLC: ' + symbol)
        frames[symbol] = frame
    return frames


def signal_targets(record, metadata, frames):
    """Return bar-close targets, before execution delay or any PnL accounting.

    Input frames must already obey the data contract. The CSV entry point adds
    structural checks, but cannot certify how an external archive was collected.
    """
    study = record['study']
    if study not in SUPPORTED:
        raise ValueError('This study has a source reference, not a CSV signal adapter; read its recipe')
    index = next(iter(frames.values())).index
    if len(index) <= metadata['warmup_bars']:
        raise ValueError('Supply more than ' + str(metadata['warmup_bars']) + ' bars including warm-up')
    spec = SimpleNamespace(family=record['family'], params=record['parameters'],
                           scope=metadata['scope'], warmup_bars=metadata['warmup_bars'],
                           system=record['definition'])
    if study == 'hourly':
        batch = metadata['batch']
        if batch == 1:
            event, strength = ref.hourly1__build_raw_signal(spec, frames, {}, index)
            event = ref.hourly1__apply_scope(event, strength, spec.scope)
            return ref.hourly1__hold_standalone(event, int(spec.params['hold'])).clip(-1, 1)
        return getattr(ref, 'hourly'+str(batch)+'__raw_event')(spec, frames, index)
    fields = ('open','high','low','close','volume')
    features = {name: pd.DataFrame({s: f[name] for s,f in frames.items()}, index=index) for name in fields}
    common = set.intersection(*(set(f.columns) for f in frames.values()))
    micro = {name: pd.DataFrame({s: f[name] for s,f in frames.items()}, index=index) for name in common}
    age = pd.Series(np.arange(1, len(index)+1), index=index)
    if study == 'continuous':
        signal = ref.bars15__build_signal_matrix(spec, features, age)
    elif study == 'independent':
        # All published independent families use OHLCV, not these unused inputs.
        signal = ref.independent__build_extension_signal(spec, features, None, None, None, age)
    elif study == 'flow-positions':
        signal = ref.flow15__build_signal(spec, features, micro, age)
    elif study == 'native-five':
        signal = ref.bars5__build_signal(spec, features, micro, age)
    else:
        signal = ref.assets5__build_signal(spec, features, micro, age)
    signal = signal.reindex(columns=universe(record), fill_value=0.)
    if spec.scope == 'basket':
        gross = signal.abs().sum(axis=1)
        return signal.div(gross.where(gross > 1., 1.), axis=0).fillna(0.)
    symbol = spec.scope if spec.scope.endswith('USDT') else spec.scope+'USDT'
    target = signal.mul(0.)
    target[symbol] = signal[symbol]
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', required=True)
    parser.add_argument('--input', help='Prepared long-form CSV; see README.md')
    parser.add_argument('--output', help='A new target CSV; existing files are never replaced')
    args = parser.parse_args()
    record, metadata = load_record(args.record)
    if not args.input:
        print(json.dumps({'record':record['id'], 'family':record['family'],
                          'parameters':record['parameters'], 'reconstruction':metadata,
                          'required_symbols':universe(record), 'csv_adapter':record['study'] in SUPPORTED}, indent=2))
        return
    if not args.output:
        parser.error('--output is required with --input')
    destination = Path(args.output)
    if destination.exists():
        raise FileExistsError('Refusing to overwrite an existing output')
    if record['study'] not in SUPPORTED:
        raise ValueError('No CSV adapter for this study; inspect its exact source reference')
    frames = load_csv(args.input, record)
    target = signal_targets(record, metadata, frames)
    if not np.isfinite(target.to_numpy()).all() or (target.abs().sum(axis=1) > 1.+1e-12).any():
        raise ValueError('Invalid target weights')
    result = target.copy()
    result.insert(0, 'earliest_entry_utc', target.index+pd.Timedelta(record['timeframe'].replace('m','min')))
    result.index.name = 'bar_open_utc'
    result.to_csv(destination)
    print(json.dumps({'record':record['id'], 'rows':len(result), 'active_rows':int(target.abs().sum(axis=1).gt(0).sum()),
                      'output':str(destination), 'meaning':'Targets at bar close, before execution; no historical PnL replay'}))


if __name__ == '__main__':
    main()
