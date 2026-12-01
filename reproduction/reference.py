"""Approved signal references extracted from the archived implementations.
Only public families are included. Names are flattened; formulas are retained.
This module does not load data, trade, or reproduce a complete historical run.
See README.md for contracts, verification scope and execution limitations.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
import numpy as np
import pandas as pd
universe3__SYMBOLS = ('BTCUSDT', 'ETHUSDT', 'SOLUSDT')


universe3__LEGS = tuple((f'{market}:{symbol}' for market in ('spot', 'futures') for symbol in universe3__SYMBOLS))


def universe3__empty_targets(index):
    return pd.DataFrame(0.0, index=index, columns=universe3__LEGS)


hourly_ledger__BAR_INTERVAL = pd.Timedelta('1h')


hourly_ledger__COST_RATES = {'BTCUSDT': 0.00075, 'ETHUSDT': 0.00085, 'SOLUSDT': 0.00105, 'BNBUSDT': 0.00095, 'XRPUSDT': 0.0011, 'DOGEUSDT': 0.0012}


hourly_ledger__DANGER_EQUITY = 500.0


@dataclass(frozen=True)
class hourly_ledger__ExecutionArrays:
    index: pd.DatetimeIndex
    symbols: tuple[str, ...]
    desired: np.ndarray
    price_returns: np.ndarray
    funding_open: np.ndarray
    funding_inside: np.ndarray
    adverse_returns: np.ndarray
    cost_rates: np.ndarray
    valid_bar: np.ndarray


hourly_ledger__MAINTENANCE_RATE = 0.0045


hourly_ledger__MAX_RESEARCH_GROSS = 12.0


@dataclass(frozen=True)
class hourly_ledger__PathSummary:
    terminal_equity: float
    minimum_equity: float
    maximum_drawdown: float
    danger_below_500: bool
    liquidation: bool
    bars: int


hourly_ledger__STARTING_EQUITY = 1000.0


hourly_ledger__SYMBOLS = ('BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'DOGEUSDT')


hourly_ledger__VARIANTS = {'base': {'cost_mult': 1.0, 'delay_bars': 1}, 'cost2': {'cost_mult': 2.0, 'delay_bars': 1}, 'delay2h': {'cost_mult': 1.0, 'delay_bars': 2}}


def hourly_ledger__cap_gross(values, gross_cap):
    if not 0.0 < gross_cap <= hourly_ledger__MAX_RESEARCH_GROSS:
        raise ValueError(f'gross_cap must be in (0, {hourly_ledger__MAX_RESEARCH_GROSS:g}]')
    gross = np.abs(values).sum(axis=1)
    scale = np.divide(gross_cap, gross, out=np.ones_like(gross, dtype=float), where=gross > gross_cap)
    return values * scale[:, None]


def hourly_ledger__validate_hourly_index(index, *, require_complete=False):
    if not isinstance(index, pd.DatetimeIndex):
        raise TypeError('1h engine requires a DatetimeIndex')
    if index.tz is None or str(index.tz) != 'UTC':
        raise ValueError('1h timestamps must be timezone-aware UTC')
    if not index.is_monotonic_increasing or not index.is_unique:
        raise ValueError('1h timestamps must be sorted and unique')
    if ((index.minute != 0) | (index.second != 0) | (index.microsecond != 0)).any():
        raise ValueError('1h bars must be aligned to exact UTC hours')
    if require_complete and len(index) > 1:
        if not index.to_series().diff().iloc[1:].eq(hourly_ledger__BAR_INTERVAL).all():
            raise ValueError('1h panel contains a missing hour')


def hourly_ledger__consecutive_age(index):
    hourly_ledger__validate_hourly_index(index)
    contiguous = index.to_series().diff().eq(hourly_ledger__BAR_INTERVAL).to_numpy(dtype=bool)
    age = np.ones(len(index), dtype=np.int32)
    for number in range(1, len(index)):
        age[number] = age[number - 1] + 1 if contiguous[number] else 1
    return pd.Series(age, index=index, name='consecutive_hour_age')


def hourly_ledger__market_arrays(frames, index, symbols):
    hourly_ledger__validate_hourly_index(index)
    symbols = tuple(symbols)
    opens = np.column_stack([frames[symbol].open.reindex(index).to_numpy(dtype=float) for symbol in symbols])
    next_opens = np.roll(opens, -1, axis=0)
    next_opens[-1] = opens[-1]
    price_returns = next_opens / opens - 1.0
    current = pd.Series(index, index=index)
    valid_bar = current.shift(-1).sub(current).eq(hourly_ledger__BAR_INTERVAL).to_numpy(dtype=bool).copy()
    if len(valid_bar):
        valid_bar[-1] = False
    price_returns[~valid_bar] = 0.0

    def matrix(field, fallback=None):
        columns = []
        for symbol in symbols:
            frame = frames[symbol]
            selected = field if field in frame else fallback
            if selected is None:
                columns.append(np.zeros(len(index), dtype=float))
            else:
                columns.append(frame[selected].reindex(index).fillna(0.0).to_numpy(dtype=float))
        return np.column_stack(columns)
    mark_open = matrix('mark_open', 'open')
    mark_low = matrix('mark_low', 'low')
    mark_high = matrix('mark_high', 'high')
    return {'price_returns': price_returns, 'funding_open': matrix('funding_open_cf'), 'funding_inside': matrix('funding_inside_cf'), 'mark_low_return': mark_low / mark_open - 1.0, 'mark_high_return': mark_high / mark_open - 1.0, 'valid_bar': valid_bar}


def hourly_ledger__execution_arrays(targets, frames, *, symbols=None, variant='base', gross_cap=1.0, cost_rates=hourly_ledger__COST_RATES):
    if variant not in hourly_ledger__VARIANTS:
        raise KeyError(f'Unknown 1h stress variant {variant}')
    selected_symbols = tuple(symbols or targets.columns.astype(str))
    index = targets.index
    hourly_ledger__validate_hourly_index(index)
    raw = targets.reindex(index, columns=selected_symbols).fillna(0.0).to_numpy(dtype=float)
    raw = hourly_ledger__cap_gross(raw, gross_cap)
    settings = hourly_ledger__VARIANTS[variant]
    delay = int(settings['delay_bars'])
    desired = np.zeros_like(raw)
    if delay < len(raw):
        desired[delay:] = raw[:-delay]
    market = hourly_ledger__market_arrays(frames, index, selected_symbols)
    valid_bar = market['valid_bar'].copy()
    valid_previous = np.r_[True, valid_bar[:-1]]
    desired[~(valid_bar & valid_previous)] = 0.0
    costs = np.asarray([float(cost_rates[symbol]) * float(settings['cost_mult']) for symbol in selected_symbols], dtype=float)
    adverse = np.where(desired >= 0.0, market['mark_low_return'], market['mark_high_return'])
    return hourly_ledger__ExecutionArrays(index=index, symbols=selected_symbols, desired=desired, price_returns=market['price_returns'], funding_open=market['funding_open'], funding_inside=market['funding_inside'], adverse_returns=adverse, cost_rates=costs, valid_bar=valid_bar)


def hourly_ledger__replay_path(arrays, *, start=0, end=None, initial_equity=hourly_ledger__STARTING_EQUITY, close_at_end=True):
    stop = len(arrays.index) if end is None else int(end)
    if not 0 <= start < stop <= len(arrays.index):
        raise ValueError('Invalid replay slice')
    equity = float(initial_equity)
    previous = np.zeros(len(arrays.symbols), dtype=float)
    previous_return = np.zeros(len(arrays.symbols), dtype=float)
    rows: list[dict[str, float | bool | pd.Timestamp]] = []
    peak = equity
    minimum = equity
    max_drawdown = 0.0
    danger = False
    liquidated = False
    final_pre = np.zeros(len(arrays.symbols), dtype=float)
    for number in range(start, stop):
        previous_growth = 1.0 + float(np.sum(previous * previous_return))
        pre = previous * (1.0 + previous_return) / max(previous_growth, 1e-12)
        desired = arrays.desired[number]
        turnover_cost = float(np.sum(np.abs(desired - pre) * arrays.cost_rates))
        gross = float(np.sum(desired * arrays.price_returns[number]))
        funding = float(np.sum(pre * arrays.funding_open[number]) + np.sum(desired * arrays.funding_inside[number]))
        adverse_pnl = float(np.sum(desired * arrays.adverse_returns[number]))
        maintenance = hourly_ledger__MAINTENANCE_RATE * float(np.abs(desired).sum())
        intrabar_factor = 1.0 - turnover_cost + adverse_pnl
        intrabar_equity = equity * intrabar_factor
        ordinary_liquidation = bool(np.abs(desired).sum() > 0.0 and intrabar_factor <= maintenance)
        if ordinary_liquidation:
            equity = 0.0
            liquidated = True
        else:
            equity *= max(0.0, 1.0 + gross - turnover_cost - funding)
        minimum = min(minimum, intrabar_equity, equity)
        danger = danger or intrabar_equity < hourly_ledger__DANGER_EQUITY or equity < hourly_ledger__DANGER_EQUITY
        peak = max(peak, equity)
        if peak > 0.0:
            max_drawdown = max(max_drawdown, 1.0 - equity / peak)
        rows.append({'timestamp': arrays.index[number], 'equity': equity, 'intrabar_equity': intrabar_equity, 'gross': float(np.abs(desired).sum()), 'turnover_cost': turnover_cost, 'funding': funding, 'liquidation': ordinary_liquidation})
        final_growth = 1.0 + gross
        final_pre = desired * (1.0 + arrays.price_returns[number]) / max(final_growth, 1e-12)
        previous = desired
        previous_return = arrays.price_returns[number]
        if liquidated:
            break
    if close_at_end and (not liquidated) and len(rows):
        exit_cost = float(np.sum(np.abs(final_pre) * arrays.cost_rates))
        equity *= max(0.0, 1.0 - exit_cost)
        rows[-1]['equity'] = equity
        rows[-1]['terminal_exit_cost'] = exit_cost
        minimum = min(minimum, equity)
        danger = danger or equity < hourly_ledger__DANGER_EQUITY
        if peak > 0.0:
            max_drawdown = max(max_drawdown, 1.0 - equity / peak)
    path = pd.DataFrame(rows).set_index('timestamp')
    summary = hourly_ledger__PathSummary(terminal_equity=float(equity), minimum_equity=float(minimum), maximum_drawdown=float(max_drawdown), danger_below_500=bool(danger), liquidation=bool(liquidated), bars=len(rows))
    return (path, summary)


events1__SAMPLE_END = pd.Timestamp('2026-07-21T00:00:00Z')


events1__SAMPLE_START = pd.Timestamp('2026-06-21T00:00:00Z')


events1__CHILD_INDEX = pd.date_range(events1__SAMPLE_START, events1__SAMPLE_END, freq='5min', inclusive='left', tz='UTC')


events1__CORE_SYMBOLS = ('BTCUSDT', 'ETHUSDT', 'SOLUSDT')


events1__CROSS_TEMPLATE_DEPENDENCIES = {'peer_liquidation_consensus': {'participants': 'peers', 'hourly': ('trades', 'liquidations')}, 'peer_flow_consensus': {'participants': 'peers', 'hourly': ('trades',)}, 'strongest_peer_cascade': {'participants': 'peers', 'hourly': ('trades', 'liquidations')}, 'peer_cascade_breadth': {'participants': 'peers', 'hourly': ('trades', 'liquidations')}, 'leader_target_event_gap': {'participants': 'peers_and_target', 'hourly': ('trades', 'liquidations')}}


events1__FAMILY_SOURCE_DEPENDENCIES = {'liquidation_cascade': {'hourly': ('trades', 'liquidations'), 'children': ()}, 'intrahour_liquidation_shape': {'hourly': ('trades', 'liquidations'), 'children': ('liquidations',)}, 'tick_flow_topology': {'hourly': ('trades',), 'children': ('trades',)}, 'liquidation_causal_oi': {'hourly': ('trades', 'liquidations', 'open_interest'), 'children': ()}}


events1__HFT_FAMILY_USABLE_PREFIX = '_hft_family_usable_'


events1__HFT_SOURCE_USABLE_PREFIX = '_hft_source_usable_'


events1__HFT_USABLE_COLUMN = '_hft_required_sources_usable'


events1__MIN_ROBUST_HISTORY = 24


events1__ROBUST_HISTORY = 168


events1__SIGNAL_INDEX = pd.date_range(events1__SAMPLE_START, events1__SAMPLE_END, freq='1h', inclusive='left', tz='UTC')


def events1__causal_robust_z(series, *, window=events1__ROBUST_HISTORY, minimum_history=events1__MIN_ROBUST_HISTORY):
    if not 1 <= minimum_history <= window:
        raise ValueError('minimum_history must be in [1, window]')
    values = series.astype(float).replace([np.inf, -np.inf], np.nan)
    prior = values.shift(1)
    rolling = prior.rolling(window, min_periods=minimum_history)
    median = rolling.median()
    mad = rolling.apply(lambda item: np.nanmedian(np.abs(item - np.nanmedian(item))), raw=True).mul(1.4826)
    fallback = rolling.std(ddof=0)
    scale = mad.where(mad.gt(1e-12), fallback).clip(lower=1e-12)
    result = values.sub(median).div(scale)
    return result.replace([np.inf, -np.inf], np.nan).clip(-50.0, 50.0)


def events1___cross_template_symbols(spec):
    dependencies = events1__CROSS_TEMPLATE_DEPENDENCIES.get(spec.template)
    if dependencies is None:
        raise KeyError(spec.template)
    peers = tuple((symbol for symbol in events1__CORE_SYMBOLS if symbol != spec.symbol))
    if dependencies['participants'] == 'peers':
        return peers
    if dependencies['participants'] == 'peers_and_target':
        return (*peers, spec.symbol)
    raise ValueError(f'invalid participant policy for {spec.template}')


def events1__source_usable_column(source):
    return f'{events1__HFT_SOURCE_USABLE_PREFIX}{source}'


def events1___state_sources_usable(state, sources):
    result = pd.Series(True, index=events1__SIGNAL_INDEX, dtype=bool)
    for source in sources:
        column = events1__source_usable_column(source)
        if column not in state:
            return pd.Series(False, index=events1__SIGNAL_INDEX, dtype=bool)
        result &= state[column].reindex(events1__SIGNAL_INDEX, fill_value=False).astype(bool)
    return result


def events1__family_usable_column(family):
    return f'{events1__HFT_FAMILY_USABLE_PREFIX}{family}'


def events1__spec_usable_mask(spec, states):
    if spec.family != 'cross_asset_event_propagation':
        column = events1__family_usable_column(spec.family)
        state = states[spec.symbol]
        if column not in state:
            return pd.Series(False, index=events1__SIGNAL_INDEX, dtype=bool)
        return state[column].reindex(events1__SIGNAL_INDEX, fill_value=False).astype(bool)
    dependencies = events1__CROSS_TEMPLATE_DEPENDENCIES[spec.template]
    masks = [events1___state_sources_usable(states[symbol], dependencies['hourly']) for symbol in events1___cross_template_symbols(spec)]
    return pd.concat(masks, axis=1).all(axis=1)


def events1___cross_asset_components(spec, states):
    peers = [symbol for symbol in events1__CORE_SYMBOLS if symbol != spec.symbol]
    all_inputs_usable = events1__spec_usable_mask(spec, states)
    peer_liq_raw = pd.DataFrame({symbol: states[symbol].liquidation_intensity_raw.mul(states[symbol].liquidation_direction) for symbol in peers}, index=events1__SIGNAL_INDEX).where(all_inputs_usable)
    peer_flow_raw = pd.DataFrame({symbol: states[symbol].flow_direction.mul(states[symbol].activity_z.clip(lower=-1.0) + 1.5) for symbol in peers}, index=events1__SIGNAL_INDEX).where(all_inputs_usable)
    peer_liq_z = pd.DataFrame({symbol: states[symbol].liquidation_intensity_z for symbol in peers}, index=events1__SIGNAL_INDEX).where(all_inputs_usable)
    target = states[spec.symbol]
    if spec.template == 'peer_liquidation_consensus':
        pressure = peer_liq_raw.mean(axis=1)
        score = events1__causal_robust_z(pressure.abs())
        direction = pressure
        secondary = peer_liq_z.mean(axis=1)
    elif spec.template == 'peer_flow_consensus':
        pressure = peer_flow_raw.mean(axis=1)
        score = events1__causal_robust_z(pressure.abs())
        direction = pressure
        secondary = pd.DataFrame({symbol: states[symbol].activity_z for symbol in peers}).mean(axis=1)
    elif spec.template == 'strongest_peer_cascade':
        valid_leader = peer_liq_z.notna().any(axis=1)
        leader = peer_liq_z.fillna(-np.inf).idxmax(axis=1)
        score = peer_liq_z.max(axis=1)
        direction = pd.Series([states[symbol].liquidation_direction.loc[stamp] for stamp, symbol in leader.items()], index=events1__SIGNAL_INDEX, dtype=float).where(valid_leader)
        secondary = peer_liq_z.mean(axis=1)
    elif spec.template == 'peer_cascade_breadth':
        raw_breadth = pd.DataFrame({symbol: states[symbol].liquidation_intensity_raw for symbol in peers}).mean(axis=1)
        score = events1__causal_robust_z(raw_breadth)
        direction = peer_liq_raw.sum(axis=1)
        secondary = peer_liq_z.min(axis=1)
    elif spec.template == 'leader_target_event_gap':
        valid_leader = peer_liq_z.notna().any(axis=1)
        leader = peer_liq_z.fillna(-np.inf).idxmax(axis=1)
        strongest = peer_liq_z.max(axis=1)
        score = strongest.sub(target.liquidation_intensity_z)
        direction = pd.Series([states[symbol].liquidation_direction.loc[stamp] for stamp, symbol in leader.items()], index=events1__SIGNAL_INDEX, dtype=float).where(valid_leader)
        secondary = strongest
    else:
        raise KeyError(spec.template)
    return (score.where(all_inputs_usable), direction.where(all_inputs_usable), secondary.where(all_inputs_usable))


def events1___hourly_state_usable(hourly, children, *, hourly_sources=('trades', 'liquidations', 'open_interest'), child_sources=('trades', 'liquidations')):
    result = pd.Series(True, index=events1__SIGNAL_INDEX, dtype=bool)
    for source in hourly_sources:
        column = events1__source_usable_column(source)
        if column not in hourly:
            return pd.Series(False, index=events1__SIGNAL_INDEX, dtype=bool)
        result &= hourly[column].reindex(events1__SIGNAL_INDEX, fill_value=False).astype(bool)
    for source in child_sources:
        column = events1__source_usable_column(source)
        if column not in children:
            return pd.Series(False, index=events1__SIGNAL_INDEX, dtype=bool)
        child_usable = children[column].reindex(events1__CHILD_INDEX, fill_value=False).astype(bool)
        child_hour_usable = pd.Series(child_usable.to_numpy(dtype=bool).reshape(len(events1__SIGNAL_INDEX), 12).all(axis=1), index=events1__SIGNAL_INDEX)
        result &= child_hour_usable
    return result


def events1___family_source_masks(hourly, children):
    return {family: events1___hourly_state_usable(hourly, children, hourly_sources=dependencies['hourly'], child_sources=dependencies['children']) for family, dependencies in events1__FAMILY_SOURCE_DEPENDENCIES.items()}


def events1___reshape_child(series):
    aligned = series.reindex(events1__CHILD_INDEX).to_numpy(dtype=float)
    if aligned.size != len(events1__SIGNAL_INDEX) * 12:
        raise RuntimeError('5m child panel does not contain 12 children per hour')
    return aligned.reshape(len(events1__SIGNAL_INDEX), 12)


def events1__family_components(spec, states):
    state = states[spec.symbol]
    if spec.family == 'liquidation_cascade':
        if spec.template.startswith('total_'):
            score = state.liquidation_intensity_z
        elif spec.template == 'count_burst':
            score = state.liquidation_count_z
        elif spec.template == 'concentrated':
            score = state.liquidation_concentration_z
        else:
            raise KeyError(spec.template)
        direction = state.liquidation_direction
        secondary = state.liquidation_intensity_z
    elif spec.family == 'intrahour_liquidation_shape':
        mapping = {'backloaded': ('liq_shape_backloaded_z', 'liq_direction_back'), 'terminal_burst': ('liq_shape_terminal_z', 'liq_direction_terminal'), 'burst_lateness': ('liq_shape_lateness_z', 'liq_direction_back'), 'clustered_bin': ('liq_shape_cluster_z', 'liq_direction_max_bin'), 'direction_persistence': ('liq_shape_persistence_z', 'liq_direction_total')}
        score_column, direction_column = mapping[spec.template]
        score = state[score_column]
        direction = state[direction_column]
        secondary = state.liquidation_intensity_z
    elif spec.family == 'tick_flow_topology':
        mapping = {'direction_persistence': ('flow_topology_persistence_z', 'flow_direction_total'), 'flow_acceleration': ('flow_topology_acceleration_z', 'flow_direction_back'), 'terminal_pressure': ('flow_topology_terminal_z', 'flow_direction_terminal'), 'half_hour_reversal': ('flow_topology_reversal_z', 'flow_direction_back'), 'largest_trade_cluster': ('flow_topology_largest_trade_z', 'flow_direction_largest_bin')}
        score_column, direction_column = mapping[spec.template]
        score = state[score_column]
        direction = state[direction_column]
        secondary = state.activity_z
    elif spec.family == 'liquidation_causal_oi':
        if spec.template == 'oi_1h_unwind':
            score = (state.liquidation_intensity_z - state.oi1_z) / np.sqrt(2.0)
            score = score.where(state.oi1_raw.lt(0.0))
            secondary = -state.oi1_z
        elif spec.template == 'oi_4h_unwind':
            score = (state.liquidation_intensity_z - state.oi4_z) / np.sqrt(2.0)
            score = score.where(state.oi4_raw.lt(0.0))
            secondary = -state.oi4_z
        elif spec.template == 'oi_value_1h_unwind':
            score = (state.liquidation_intensity_z - state.oi_value1_z) / np.sqrt(2.0)
            score = score.where(state.oi_value1_raw.lt(0.0))
            secondary = -state.oi_value1_z
        elif spec.template == 'unwind_efficiency':
            score = state.unwind_efficiency_z
            secondary = -state.oi_value1_z
        elif spec.template == 'unwind_acceleration':
            score = (state.liquidation_intensity_z + state.oi_unwind_acceleration_z) / np.sqrt(2.0)
            score = score.where(state.oi1_raw.lt(0.0))
            secondary = state.liquidation_intensity_z
        else:
            raise KeyError(spec.template)
        direction = state.liquidation_direction
    elif spec.family == 'cross_asset_event_propagation':
        return events1___cross_asset_components(spec, states)
    else:
        raise KeyError(spec.family)
    return (score, direction, secondary)


def events1__onset_debounced_hold(condition, direction, *, hold_hours, debounce_hours, signal_index=None):
    if signal_index is None:
        signal_index = events1__SIGNAL_INDEX
    if hold_hours not in (1, 3, 6):
        raise ValueError('hold_hours must be one of 1, 3, 6')
    if debounce_hours < hold_hours:
        raise ValueError('debounce_hours must not be shorter than the hold')
    active = condition.reindex(signal_index).fillna(False).astype(bool)
    signed = np.sign(direction.reindex(signal_index).fillna(0.0).to_numpy(dtype=float))
    previous_active = active.shift(1, fill_value=False)
    previous_signed = np.r_[0.0, signed[:-1]]
    sign_change = pd.Series(signed != previous_signed, index=signal_index)
    raw_onset = active & (~previous_active | sign_change)
    raw_onset &= pd.Series(signed != 0.0, index=signal_index)
    accepted = np.zeros(len(signal_index), dtype=bool)
    target = np.zeros(len(signal_index), dtype=float)
    last_accepted = -10 ** 9
    latest_full_hold_entry = len(signal_index) - hold_hours - 1
    for number in np.flatnonzero(raw_onset.to_numpy(dtype=bool)):
        if number > latest_full_hold_entry:
            continue
        if number - last_accepted < debounce_hours:
            continue
        accepted[number] = True
        target[number:min(number + hold_hours, len(target))] = signed[number]
        last_accepted = int(number)
    if len(target):
        target[-1] = 0.0
        accepted[-1] = False
    return (pd.Series(target, index=signal_index, name='target'), pd.Series(accepted, index=signal_index, name='accepted_entry'), raw_onset.rename('raw_onset'))


def events1__build_signal(spec, states):
    score, direction, secondary = events1__family_components(spec, states)
    usable = events1__spec_usable_mask(spec, states)
    condition = (score.ge(spec.threshold) & direction.abs().ge(spec.direction_floor) & secondary.ge(spec.secondary_floor) & usable).fillna(False)
    signed_direction = direction if spec.mode == 'follow' else -direction
    return events1__onset_debounced_hold(condition, signed_direction, hold_hours=spec.hold_hours, debounce_hours=spec.debounce_hours)


def events1__build_symbol_state(hourly, children):
    hourly_masks = {source: hourly.get(events1__source_usable_column(source), pd.Series(False, index=hourly.index, dtype=bool)).reindex(events1__SIGNAL_INDEX, fill_value=False).astype(bool) for source in ('trades', 'liquidations', 'open_interest')}
    child_masks = {source: children.get(events1__source_usable_column(source), pd.Series(False, index=children.index, dtype=bool)).reindex(events1__CHILD_INDEX, fill_value=False).astype(bool) for source in ('trades', 'liquidations')}
    family_masks = events1___family_source_masks(hourly, children)
    hourly_trade = hourly_masks['trades']
    hourly_liquidation = hourly_trade & hourly_masks['liquidations']
    hourly_oi = hourly_masks['open_interest']
    trade_notional = hourly.trade_notional.astype(float).where(hourly_trade).clip(lower=1.0)
    liquidation_notional = hourly.liquidation_notional.astype(float).where(hourly_liquidation)
    liquidation_intensity = np.log1p(liquidation_notional.div(trade_notional).mul(1000000.0))
    liquidation_imbalance = hourly.liquidation_imbalance.astype(float).fillna(0.0).where(hourly_liquidation)
    flow_imbalance = hourly.trade_imbalance.astype(float).fillna(0.0).where(hourly_trade)
    state = pd.DataFrame(index=events1__SIGNAL_INDEX)
    state['liquidation_intensity_raw'] = liquidation_intensity
    state['liquidation_intensity_z'] = events1__causal_robust_z(liquidation_intensity)
    state['liquidation_count_z'] = events1__causal_robust_z(np.log1p(hourly.liquidation_count.astype(float).where(hourly_liquidation)))
    state['liquidation_concentration_z'] = events1__causal_robust_z(hourly.liquidation_largest_share.astype(float).fillna(0.0).where(hourly_liquidation))
    state['liquidation_direction'] = liquidation_imbalance
    state['flow_direction'] = flow_imbalance
    state['activity_z'] = events1__causal_robust_z(np.log(trade_notional))
    for column, output in (('oi_change_1h', 'oi1'), ('oi_change_4h', 'oi4'), ('oi_value_change_1h', 'oi_value1')):
        values = hourly[column].astype(float).where(hourly_oi).replace([np.inf, -np.inf], np.nan)
        state[f'{output}_raw'] = values
        state[f'{output}_z'] = events1__causal_robust_z(values)
    oi_acceleration = -(state.oi1_raw - state.oi4_raw.div(4.0))
    state['oi_unwind_acceleration_z'] = events1__causal_robust_z(oi_acceleration)
    oi_dollar_decline = hourly.open_interest_value.astype(float).where(hourly_oi).mul((-state.oi_value1_raw).clip(lower=0.0))
    oi_dollar_decline = oi_dollar_decline.where(oi_dollar_decline.gt(0.0))
    unwind_efficiency = np.log1p(liquidation_notional.div(oi_dollar_decline))
    state['unwind_efficiency_z'] = events1__causal_robust_z(unwind_efficiency)

    def child_values(column, source):
        return events1___reshape_child(children[column].astype(float).where(child_masks[source]))
    liq = child_values('liquidation_notional', 'liquidations')
    signed_liq = child_values('signed_liquidation_notional', 'liquidations')
    trade = child_values('trade_notional', 'trades')
    signed_trade = child_values('trade_signed_notional', 'trades')
    trade_max = child_values('trade_max_notional', 'trades')

    def series(values, usable):
        return pd.Series(values, index=events1__SIGNAL_INDEX, dtype=float).where(usable)
    liq_total = liq.sum(axis=1)
    liq_front = liq[:, :6].sum(axis=1)
    liq_back = liq[:, 6:].sum(axis=1)
    liq_terminal = liq[:, 9:].sum(axis=1)
    signed_liq_total = signed_liq.sum(axis=1)
    signed_liq_back = signed_liq[:, 6:].sum(axis=1)
    signed_liq_terminal = signed_liq[:, 9:].sum(axis=1)
    liq_max_index = np.argmax(liq, axis=1)
    signed_liq_max = signed_liq[np.arange(len(liq)), liq_max_index]
    child_axis = np.arange(12, dtype=float)
    liq_lateness = np.divide((liq * child_axis[None, :]).sum(axis=1), liq_total, out=np.zeros(len(liq_total), dtype=float), where=liq_total > 0.0) / 11.0
    liq_nonzero = liq > 0.0
    liq_direction_consistency = np.divide(np.abs(np.sign(signed_liq).sum(axis=1)), liq_nonzero.sum(axis=1), out=np.zeros(len(liq_total), dtype=float), where=liq_nonzero.sum(axis=1) > 0)
    child_liq_features = {'liq_shape_backloaded_z': events1__causal_robust_z(series(np.divide(liq_back - liq_front, liq_total, out=np.zeros(len(liq_total)), where=liq_total > 0.0), family_masks['intrahour_liquidation_shape'])), 'liq_shape_terminal_z': events1__causal_robust_z(series(np.divide(liq_terminal, liq_total, out=np.zeros(len(liq_total)), where=liq_total > 0.0), family_masks['intrahour_liquidation_shape'])), 'liq_shape_lateness_z': events1__causal_robust_z(series(liq_lateness, family_masks['intrahour_liquidation_shape'])), 'liq_shape_cluster_z': events1__causal_robust_z(series(np.divide(liq.max(axis=1), liq_total, out=np.zeros(len(liq_total)), where=liq_total > 0.0), family_masks['intrahour_liquidation_shape'])), 'liq_shape_persistence_z': events1__causal_robust_z(series(liq_direction_consistency, family_masks['intrahour_liquidation_shape']))}
    for name, values in child_liq_features.items():
        state[name] = values
    state['liq_direction_total'] = series(np.divide(signed_liq_total, liq_total, out=np.zeros(len(liq_total)), where=liq_total > 0.0), family_masks['intrahour_liquidation_shape'])
    state['liq_direction_back'] = series(np.divide(signed_liq_back, liq_back, out=np.zeros(len(liq_total)), where=liq_back > 0.0), family_masks['intrahour_liquidation_shape'])
    state['liq_direction_terminal'] = series(np.divide(signed_liq_terminal, liq_terminal, out=np.zeros(len(liq_total)), where=liq_terminal > 0.0), family_masks['intrahour_liquidation_shape'])
    state['liq_direction_max_bin'] = series(np.sign(signed_liq_max), family_masks['intrahour_liquidation_shape'])
    trade_total = trade.sum(axis=1)
    trade_front = trade[:, :6].sum(axis=1)
    trade_back = trade[:, 6:].sum(axis=1)
    trade_terminal = trade[:, 9:].sum(axis=1)
    signed_trade_total = signed_trade.sum(axis=1)
    signed_trade_front = signed_trade[:, :6].sum(axis=1)
    signed_trade_back = signed_trade[:, 6:].sum(axis=1)
    signed_trade_terminal = signed_trade[:, 9:].sum(axis=1)
    flow_total = np.divide(signed_trade_total, trade_total, out=np.zeros(len(trade_total)), where=trade_total > 0.0)
    flow_front = np.divide(signed_trade_front, trade_front, out=np.zeros(len(trade_total)), where=trade_front > 0.0)
    flow_back = np.divide(signed_trade_back, trade_back, out=np.zeros(len(trade_total)), where=trade_back > 0.0)
    flow_terminal = np.divide(signed_trade_terminal, trade_terminal, out=np.zeros(len(trade_total)), where=trade_terminal > 0.0)
    flow_persistence = np.abs(np.sign(signed_trade).sum(axis=1)) / 12.0
    flow_acceleration = np.abs(flow_back) - np.abs(flow_front)
    flow_reversal = np.maximum(0.0, -(flow_front * flow_back))
    trade_max_index = np.argmax(trade_max, axis=1)
    trade_max_direction = np.sign(signed_trade[np.arange(len(trade_total)), trade_max_index])
    state['flow_topology_persistence_z'] = events1__causal_robust_z(series(flow_persistence, family_masks['tick_flow_topology']))
    state['flow_topology_acceleration_z'] = events1__causal_robust_z(series(flow_acceleration, family_masks['tick_flow_topology']))
    state['flow_topology_terminal_z'] = events1__causal_robust_z(series(np.abs(flow_terminal), family_masks['tick_flow_topology']))
    state['flow_topology_reversal_z'] = events1__causal_robust_z(series(flow_reversal, family_masks['tick_flow_topology']))
    state['flow_topology_largest_trade_z'] = events1__causal_robust_z(series(np.divide(trade_max.max(axis=1), trade_total, out=np.zeros(len(trade_total)), where=trade_total > 0.0), family_masks['tick_flow_topology']))
    state['flow_direction_total'] = series(flow_total, family_masks['tick_flow_topology'])
    state['flow_direction_back'] = series(flow_back, family_masks['tick_flow_topology'])
    state['flow_direction_terminal'] = series(flow_terminal, family_masks['tick_flow_topology'])
    state['flow_direction_largest_bin'] = series(trade_max_direction, family_masks['tick_flow_topology'])
    state = state.replace([np.inf, -np.inf], np.nan)
    for source, mask in hourly_masks.items():
        state[events1__source_usable_column(source)] = mask
    for family, mask in family_masks.items():
        state[events1__family_usable_column(family)] = mask
    state[events1__HFT_USABLE_COLUMN] = events1___hourly_state_usable(hourly, children)
    return state


events2__SAMPLE_END = pd.Timestamp('2026-07-21T00:00:00Z')


events2__SAMPLE_START = pd.Timestamp('2026-06-21T00:00:00Z')


events2__CHILD_INDEX = pd.date_range(events2__SAMPLE_START, events2__SAMPLE_END, freq='5min', inclusive='left', tz='UTC')


events2__FAMILY_SOURCE_DEPENDENCIES = {'trade_path_efficiency_order': {'hourly': ('trades',), 'children': ('trades',)}, 'signed_flow_impact_response': {'hourly': (), 'children': ('trades',)}, 'flow_entropy_concentration': {'hourly': (), 'children': ('trades',)}, 'position_creation_efficiency': {'hourly': ('trades', 'open_interest'), 'children': ()}}


events2__HFT_FAMILY_USABLE_PREFIX = '_hft_family_usable_'


events2__HFT_SOURCE_USABLE_PREFIX = '_hft_source_usable_'


events2__HFT_USABLE_COLUMN = '_hft_required_sources_usable'


events2__MIN_ROBUST_HISTORY = 24


events2__ROBUST_HISTORY = 168


events2__SIGNAL_INDEX = pd.date_range(events2__SAMPLE_START, events2__SAMPLE_END, freq='1h', inclusive='left', tz='UTC')


def events2___divide_array(numerator, denominator):
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    return np.divide(numerator, denominator, out=np.full(np.broadcast_shapes(numerator.shape, denominator.shape), np.nan), where=np.isfinite(numerator) & np.isfinite(denominator) & (denominator > 0.0))


def events2__source_usable_column(source):
    return f'{events2__HFT_SOURCE_USABLE_PREFIX}{source}'


def events2___hourly_state_usable(hourly, children, *, hourly_sources, child_sources):
    result = pd.Series(True, index=events2__SIGNAL_INDEX, dtype=bool)
    for source in hourly_sources:
        column = events2__source_usable_column(source)
        if column not in hourly:
            return pd.Series(False, index=events2__SIGNAL_INDEX, dtype=bool)
        result &= hourly[column].reindex(events2__SIGNAL_INDEX, fill_value=False).astype(bool)
    for source in child_sources:
        column = events2__source_usable_column(source)
        if column not in children:
            return pd.Series(False, index=events2__SIGNAL_INDEX, dtype=bool)
        child = children[column].reindex(events2__CHILD_INDEX, fill_value=False).astype(bool)
        result &= pd.Series(child.to_numpy(dtype=bool).reshape(len(events2__SIGNAL_INDEX), 12).all(axis=1), index=events2__SIGNAL_INDEX)
    return result


def events2___family_source_masks(hourly, children):
    return {family: events2___hourly_state_usable(hourly, children, hourly_sources=dependencies['hourly'], child_sources=dependencies['children']) for family, dependencies in events2__FAMILY_SOURCE_DEPENDENCIES.items()}


def events2___finite_positive(values):
    return np.where(np.isfinite(values) & (values > 0.0), values, np.nan)


def events2___reshape_child(series):
    aligned = series.reindex(events2__CHILD_INDEX).to_numpy(dtype=float)
    if aligned.size != len(events2__SIGNAL_INDEX) * 12:
        raise RuntimeError('5m panel does not contain exactly 12 children/hour')
    return aligned.reshape(len(events2__SIGNAL_INDEX), 12)


def events2___row_max(values):
    safe = np.where(np.isfinite(values), values, -np.inf)
    result = safe.max(axis=1)
    result[~np.isfinite(result)] = np.nan
    return result


def events2___row_min(values):
    safe = np.where(np.isfinite(values), values, np.inf)
    result = safe.min(axis=1)
    result[~np.isfinite(result)] = np.nan
    return result


def events2___row_sum(values):
    result = np.nansum(values, axis=1)
    result[np.isnan(values).all(axis=1)] = np.nan
    return result


def events2___source_column_mask(frame, source):
    return frame.get(events2__source_usable_column(source), pd.Series(False, index=frame.index, dtype=bool)).fillna(False).astype(bool)


def events2__family_components(spec, states):
    state = states[spec.symbol]
    if spec.family == 'trade_path_efficiency_order':
        mapping = {'efficient_traverse': ('path_efficiency_z', 'path_direction', 'path_range_z'), 'ordered_extremes': ('path_order_z', 'path_direction', 'path_range_z'), 'terminal_close': ('path_terminal_z', 'path_terminal_direction', 'path_range_z'), 'late_acceleration': ('path_late_acceleration_z', 'path_back_direction', 'path_range_z'), 'path_rejection': ('path_rejection_z', 'path_back_direction', 'path_range_z')}
    elif spec.family == 'signed_flow_impact_response':
        mapping = {'hourly_alignment': ('impact_hourly_alignment_z', 'impact_flow_direction', 'impact_flow_magnitude_z'), 'early_followthrough': ('impact_early_followthrough_z', 'impact_front_direction', 'impact_front_flow_magnitude_z'), 'terminal_followthrough': ('impact_terminal_followthrough_z', 'impact_terminal_direction', 'impact_terminal_flow_magnitude_z'), 'flow_absorption': ('impact_absorption_z', 'impact_flow_direction', 'impact_flow_magnitude_z'), 'impact_acceleration': ('impact_acceleration_z', 'impact_back_direction', 'impact_back_flow_magnitude_z')}
    elif spec.family == 'flow_entropy_concentration':
        mapping = {'diffuse_pressure': ('entropy_diffuse_z', 'entropy_total_direction', 'entropy_flow_magnitude_z'), 'burst_pressure': ('entropy_burst_z', 'entropy_max_bin_direction', 'entropy_flow_magnitude_z'), 'terminal_participation': ('entropy_terminal_share_z', 'entropy_terminal_direction', 'entropy_terminal_flow_magnitude_z'), 'frontloaded_participation': ('entropy_front_share_z', 'entropy_front_direction', 'entropy_flow_magnitude_z'), 'two_way_churn': ('entropy_two_way_churn_z', 'entropy_terminal_direction', 'entropy_terminal_flow_magnitude_z')}
    elif spec.family == 'position_creation_efficiency':
        mapping = {'efficient_build': ('position_creation_efficiency_z', 'position_flow_direction', 'position_flow_magnitude_z'), 'efficient_unwind': ('position_unwind_efficiency_z', 'position_price_direction', 'position_price_magnitude_z'), 'flow_backed_build': ('position_flow_backed_build_z', 'position_flow_direction', 'position_flow_magnitude_z'), 'price_backed_build': ('position_price_backed_build_z', 'position_price_direction', 'position_price_magnitude_z'), 'high_turnover_churn': ('position_turnover_churn_z', 'position_flow_direction', 'position_activity_z')}
    else:
        raise KeyError(spec.family)
    if spec.template not in mapping:
        raise KeyError(spec.template)
    score, direction, secondary = mapping[spec.template]
    return (state[score], state[direction], state[secondary])


def events2__onset_debounced_hold(condition, direction, *, hold_hours, debounce_hours, signal_index=None):
    if signal_index is None:
        signal_index = events2__SIGNAL_INDEX
    return events1__onset_debounced_hold(condition, direction, hold_hours=hold_hours, debounce_hours=debounce_hours, signal_index=signal_index)


def events2__family_usable_column(family):
    return f'{events2__HFT_FAMILY_USABLE_PREFIX}{family}'


def events2__spec_usable_mask(spec, states):
    if spec.family not in events2__FAMILY_SOURCE_DEPENDENCIES:
        raise KeyError(spec.family)
    if spec.symbol not in states:
        return pd.Series(False, index=events2__SIGNAL_INDEX, dtype=bool)
    column = events2__family_usable_column(spec.family)
    if column not in states[spec.symbol]:
        return pd.Series(False, index=events2__SIGNAL_INDEX, dtype=bool)
    return states[spec.symbol][column].reindex(events2__SIGNAL_INDEX, fill_value=False).astype(bool)


def events2__build_signal(spec, states):
    if spec.mode not in {'follow', 'fade'}:
        raise ValueError(f'invalid response mode {spec.mode!r}')
    score, direction, secondary = events2__family_components(spec, states)
    usable = events2__spec_usable_mask(spec, states)
    condition = (score.ge(spec.threshold) & direction.abs().ge(spec.direction_floor) & secondary.ge(spec.secondary_floor) & usable).fillna(False)
    response = direction if spec.mode == 'follow' else -direction
    return events2__onset_debounced_hold(condition, response, hold_hours=spec.hold_hours, debounce_hours=spec.debounce_hours)


def events2__causal_robust_z(series, *, window=events2__ROBUST_HISTORY, minimum_history=events2__MIN_ROBUST_HISTORY):
    return events1__causal_robust_z(series, window=window, minimum_history=minimum_history)


def events2__build_symbol_state(hourly, children):
    hourly_masks = {source: events2___source_column_mask(hourly, source).reindex(events2__SIGNAL_INDEX, fill_value=False) for source in ('trades', 'mark_price', 'open_interest')}
    child_masks = {source: events2___source_column_mask(children, source).reindex(events2__CHILD_INDEX, fill_value=False) for source in ('trades', 'mark_price')}
    family_masks = events2___family_source_masks(hourly, children)

    def child_values(column, source):
        if column not in children:
            raise ValueError(f'5m panel lacks {column}')
        values = children[column].astype(float).where(child_masks[source])
        return events2___reshape_child(values)

    def hourly_values(column, source):
        if column not in hourly:
            raise ValueError(f'1h panel lacks {column}')
        return hourly[column].astype(float).reindex(events2__SIGNAL_INDEX).where(hourly_masks[source])

    def series(values, family):
        return pd.Series(values, index=events2__SIGNAL_INDEX, dtype=float).where(family_masks[family])
    state = pd.DataFrame(index=events2__SIGNAL_INDEX)
    trade_first = events2___finite_positive(child_values('trade_price_first', 'trades'))
    trade_last = events2___finite_positive(child_values('trade_price_last', 'trades'))
    trade_high = events2___finite_positive(child_values('trade_price_high', 'trades'))
    trade_low = events2___finite_positive(child_values('trade_price_low', 'trades'))
    trade_notional = child_values('trade_notional', 'trades')
    trade_signed = child_values('trade_signed_notional', 'trades')
    total_notional = events2___row_sum(trade_notional)
    total_signed = events2___row_sum(trade_signed)
    path_returns = np.full_like(trade_last, np.nan, dtype=float)
    path_returns[:, 0] = np.log(events2___divide_array(trade_last[:, 0], trade_first[:, 0]))
    path_returns[:, 1:] = np.log(events2___divide_array(trade_last[:, 1:], trade_last[:, :-1]))
    hour_return = np.log(events2___divide_array(trade_last[:, -1], trade_first[:, 0]))
    hour_high = events2___row_max(trade_high)
    hour_low = events2___row_min(trade_low)
    range_return = np.log(events2___divide_array(hour_high, hour_low))
    path_variation = events2___row_sum(np.abs(path_returns))
    path_efficiency = np.clip(events2___divide_array(np.abs(hour_return), path_variation), 0.0, 1.0)
    price_direction = np.clip(events2___divide_array(hour_return, range_return), -1.0, 1.0)
    front_return = np.log(events2___divide_array(trade_last[:, 5], trade_first[:, 0]))
    back_return = np.log(events2___divide_array(trade_last[:, -1], trade_last[:, 5]))
    back_direction = np.clip(events2___divide_array(back_return, range_return), -1.0, 1.0)
    front_direction = np.clip(events2___divide_array(front_return, range_return), -1.0, 1.0)
    close_location = events2___divide_array(trade_last[:, -1] - hour_low, hour_high - hour_low)
    close_signed = np.clip(2.0 * close_location - 1.0, -1.0, 1.0)
    high_index = np.argmax(np.where(np.isfinite(trade_high), trade_high, -np.inf), axis=1)
    low_index = np.argmin(np.where(np.isfinite(trade_low), trade_low, np.inf), axis=1)
    extreme_separation = high_index.astype(float) - low_index.astype(float)
    ordered_extremes = np.sign(hour_return) * extreme_separation / 11.0
    ordered_extremes[high_index == low_index] = np.nan
    late_acceleration = np.abs(back_return) - np.abs(front_return)
    rejection = 1.0 - np.clip(events2___divide_array(np.abs(hour_return), range_return), 0.0, 1.0)
    path_family = 'trade_path_efficiency_order'
    path_raw = {'path_efficiency_raw': path_efficiency, 'path_order_raw': ordered_extremes, 'path_terminal_raw': np.abs(close_signed), 'path_late_acceleration_raw': late_acceleration, 'path_rejection_raw': rejection, 'path_range_raw': range_return}
    for name, values in path_raw.items():
        raw = series(values, path_family)
        state[name] = raw
        state[name.removesuffix('_raw') + '_z'] = events2__causal_robust_z(raw)
    state['path_direction'] = series(price_direction, path_family)
    state['path_terminal_direction'] = series(close_signed, path_family)
    state['path_back_direction'] = series(back_direction, path_family)
    flow_total = events2___divide_array(total_signed, total_notional)
    front_notional = events2___row_sum(trade_notional[:, :6])
    back_notional = events2___row_sum(trade_notional[:, 6:])
    terminal_notional = events2___row_sum(trade_notional[:, 9:])
    flow_front = events2___divide_array(events2___row_sum(trade_signed[:, :6]), front_notional)
    flow_back = events2___divide_array(events2___row_sum(trade_signed[:, 6:]), back_notional)
    flow_terminal = events2___divide_array(events2___row_sum(trade_signed[:, 9:]), terminal_notional)
    hourly_alignment = flow_total * price_direction
    early_followthrough = flow_front * back_direction
    terminal_followthrough = flow_terminal * back_direction
    flow_absorption = np.abs(flow_total) * (1.0 - np.abs(price_direction))
    impact_acceleration = flow_back * back_direction - flow_front * front_direction
    impact_family = 'signed_flow_impact_response'
    impact_raw = {'impact_hourly_alignment_raw': hourly_alignment, 'impact_early_followthrough_raw': early_followthrough, 'impact_terminal_followthrough_raw': terminal_followthrough, 'impact_absorption_raw': flow_absorption, 'impact_acceleration_raw': impact_acceleration, 'impact_flow_magnitude_raw': np.abs(flow_total), 'impact_front_flow_magnitude_raw': np.abs(flow_front), 'impact_back_flow_magnitude_raw': np.abs(flow_back), 'impact_terminal_flow_magnitude_raw': np.abs(flow_terminal)}
    for name, values in impact_raw.items():
        raw = series(values, impact_family)
        state[name] = raw
        state[name.removesuffix('_raw') + '_z'] = events2__causal_robust_z(raw)
    state['impact_flow_direction'] = series(flow_total, impact_family)
    state['impact_front_direction'] = series(flow_front, impact_family)
    state['impact_back_direction'] = series(flow_back, impact_family)
    state['impact_terminal_direction'] = series(flow_terminal, impact_family)
    shares = events2___divide_array(trade_notional, total_notional[:, None])
    log_share = np.zeros_like(shares)
    positive_share = np.isfinite(shares) & (shares > 0.0)
    log_share[positive_share] = np.log(shares[positive_share])
    entropy = -np.nansum(shares * log_share, axis=1) / np.log(12.0)
    entropy[~np.isfinite(total_notional) | (total_notional <= 0.0)] = np.nan
    hhi = np.nansum(np.square(shares), axis=1)
    hhi[~np.isfinite(total_notional) | (total_notional <= 0.0)] = np.nan
    terminal_share = events2___row_sum(shares[:, 9:])
    front_share = events2___row_sum(shares[:, :3])
    gross_directional = events2___divide_array(events2___row_sum(np.abs(trade_signed)), total_notional)
    two_way_churn = np.maximum(gross_directional - np.abs(flow_total), 0.0)
    max_bin = np.argmax(np.where(np.isfinite(trade_notional), trade_notional, -np.inf), axis=1)
    max_bin_notional = trade_notional[np.arange(len(trade_notional)), max_bin]
    max_bin_signed = trade_signed[np.arange(len(trade_signed)), max_bin]
    max_bin_direction = events2___divide_array(max_bin_signed, max_bin_notional)
    front3_direction = events2___divide_array(events2___row_sum(trade_signed[:, :3]), events2___row_sum(trade_notional[:, :3]))
    entropy_family = 'flow_entropy_concentration'
    entropy_raw = {'entropy_diffuse_raw': entropy, 'entropy_burst_raw': hhi, 'entropy_terminal_share_raw': terminal_share, 'entropy_front_share_raw': front_share, 'entropy_two_way_churn_raw': two_way_churn, 'entropy_flow_magnitude_raw': np.abs(flow_total), 'entropy_terminal_flow_magnitude_raw': np.abs(flow_terminal)}
    for name, values in entropy_raw.items():
        raw = series(values, entropy_family)
        state[name] = raw
        state[name.removesuffix('_raw') + '_z'] = events2__causal_robust_z(raw)
    state['entropy_total_direction'] = series(flow_total, entropy_family)
    state['entropy_max_bin_direction'] = series(max_bin_direction, entropy_family)
    state['entropy_terminal_direction'] = series(flow_terminal, entropy_family)
    state['entropy_front_direction'] = series(front3_direction, entropy_family)
    position_family = 'position_creation_efficiency'
    position_usable = family_masks[position_family]
    hourly_trade_notional = hourly_values('trade_notional', 'trades').where(position_usable)
    hourly_flow = hourly_values('trade_imbalance', 'trades').where(position_usable)
    hourly_return = hourly_values('trade_price_return', 'trades').where(position_usable)
    oi_value = hourly_values('open_interest_value', 'open_interest').where(position_usable)
    oi_change = hourly_values('oi_change_1h', 'open_interest').where(position_usable)
    turnover_fraction = hourly_trade_notional.div(oi_value.where(oi_value.gt(0.0)))
    creation_efficiency = oi_change.div(turnover_fraction.where(turnover_fraction.gt(0.0)))
    unexplained_turnover = turnover_fraction.sub(oi_change.abs()).clip(lower=0.0)
    creation_raw = creation_efficiency.where(position_usable)
    unwind_raw = creation_efficiency.mul(-1.0).where(position_usable)
    flow_build_raw = creation_efficiency.clip(lower=0.0).mul(hourly_flow.abs())
    price_build_raw = creation_efficiency.clip(lower=0.0).mul(hourly_return.abs())
    position_raw = {'position_creation_efficiency_raw': creation_raw, 'position_unwind_efficiency_raw': unwind_raw, 'position_flow_backed_build_raw': flow_build_raw, 'position_price_backed_build_raw': price_build_raw, 'position_turnover_churn_raw': unexplained_turnover, 'position_flow_magnitude_raw': hourly_flow.abs(), 'position_price_magnitude_raw': hourly_return.abs(), 'position_activity_raw': np.log1p(hourly_trade_notional)}
    for name, raw in position_raw.items():
        values = raw.where(position_usable).replace([np.inf, -np.inf], np.nan)
        state[name] = values
        state[name.removesuffix('_raw') + '_z'] = events2__causal_robust_z(values)
    state['position_flow_direction'] = hourly_flow.where(position_usable)
    state['position_price_direction'] = np.sign(hourly_return).where(position_usable)
    for source, mask in hourly_masks.items():
        state[events2__source_usable_column(source)] = mask
    for family, mask in family_masks.items():
        state[events2__family_usable_column(family)] = mask
    state[events2__HFT_USABLE_COLUMN] = pd.concat(list(hourly_masks.values()), axis=1).all(axis=1)
    return state.replace([np.inf, -np.inf], np.nan)


gates__CADENCE_READY_COLUMNS = {'liquidations': 'liquidations_archive_ready', 'mark_price': 'mark_endpoint_ready', 'open_interest': 'oi_state_ready'}


gates__GATES = {'flow_confirm': 'Admit when exceptional taker flow supports the frozen base direction.', 'flow_fade': 'Admit a frozen contrarian direction against extreme high-activity taker flow.', 'liquidation_confirm': 'Admit when a liquidation burst and forced-flow direction support the base.', 'liquidation_fade': 'Admit when the base fades a concentrated liquidation burst.', 'oi_unwind_fade': 'Admit when falling OI accompanies an extreme move that the base fades.', 'flow_liquidation_consensus': 'Admit when voluntary taker flow and forced liquidation flow agree with the base.', 'cascade_reversal': 'Admit when the base fades both an extreme liquidation cascade and mark move.'}


gates__GATE_REQUIRED_SOURCES = {'flow_confirm': ('trades',), 'flow_fade': ('trades',), 'liquidation_confirm': ('trades', 'liquidations'), 'liquidation_fade': ('trades', 'liquidations'), 'oi_unwind_fade': ('open_interest', 'mark_price'), 'flow_liquidation_consensus': ('trades', 'liquidations'), 'cascade_reversal': ('trades', 'liquidations', 'mark_price')}


gates__HFT_GATE_USABLE_PREFIX = '_hft_gate_usable_'


gates__HFT_USABLE_COLUMN = '_hft_required_sources_usable'


gates__MIN_ROBUST_HISTORY = 24


gates__ROBUST_HISTORY = 168


gates__SAMPLE_END = pd.Timestamp('2026-07-21T00:00:00Z')


gates__SAMPLE_START = pd.Timestamp('2026-06-21T00:00:00Z')


gates__SIGNAL_INDEX = pd.date_range(gates__SAMPLE_START, gates__SAMPLE_END, freq='1h', inclusive='left', tz='UTC')


def gates___target_frame(target, *, symbol=None):
    if isinstance(target, pd.Series):
        selected = symbol or (str(target.name) if target.name is not None else 'target')
        frame = target.to_frame(selected)
    elif isinstance(target, pd.DataFrame):
        frame = target.copy()
    else:
        raise TypeError('target must be a Series or DataFrame')
    if frame.columns.duplicated().any():
        raise ValueError('target columns must be unique')
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
        raise ValueError('target index must be sorted and unique')
    frame = frame.fillna(0.0).astype(float)
    if frame.abs().sum(axis=1).gt(1.0 + 1e-12).any():
        raise ValueError('frozen target exceeds 1x gross')
    if frame.ne(0.0).sum(axis=1).gt(1).any():
        raise ValueError('HFT admission supports standalone targets only')
    return frame


def gates__admit_base_target_episodes(base_full, admission, *, signal_index=gates__SIGNAL_INDEX):
    frame = gates___target_frame(base_full)
    base = frame.reindex(signal_index).fillna(0.0)
    previous = frame.shift(1).reindex(signal_index).fillna(0.0)
    active = base.abs().sum(axis=1).gt(0.0)
    entry = active & base.ne(previous).any(axis=1)
    accepted_entry = entry & admission.reindex(signal_index).fillna(False)
    output = np.zeros(base.shape, dtype=float)
    allowed = False
    values = base.to_numpy(dtype=float)
    for number in range(len(base)):
        if not bool(active.iloc[number]):
            allowed = False
        elif bool(entry.iloc[number]):
            allowed = bool(accepted_entry.iloc[number])
        if allowed:
            output[number] = values[number]
    return (pd.DataFrame(output, index=signal_index, columns=base.columns), entry.rename('base_entry'), accepted_entry.rename('accepted_entry'))


def gates__causal_robust_z(series, *, window=gates__ROBUST_HISTORY, minimum_history=gates__MIN_ROBUST_HISTORY):
    if minimum_history < 1 or minimum_history > window:
        raise ValueError('minimum_history must be in [1, window]')
    past = series.astype(float).shift(1)
    median = past.rolling(window, min_periods=minimum_history).median()
    mad = past.rolling(window, min_periods=minimum_history).apply(lambda values: np.nanmedian(np.abs(values - np.nanmedian(values))), raw=True).mul(1.4826)
    return series.astype(float).sub(median).div(mad.clip(lower=1e-12)).replace([np.inf, -np.inf], np.nan)


def gates__gate_usable_column(gate):
    if gate not in gates__GATES:
        raise KeyError(gate)
    return f'{gates__HFT_GATE_USABLE_PREFIX}{gate}'


source_quality__TRADE_QUALITY_SCHEMA_VERSION = 'trade-continuity-overlay-v2'


def source_quality__required_source_mask(panel, sources, *, minimum_l2_fraction=1.0):
    mask = pd.Series(True, index=panel.index)
    for source in sources:
        if source == 'l2':
            if 'l2_valid_fraction' not in panel:
                return pd.Series(False, index=panel.index)
            mask &= panel.l2_source_present.fillna(False)
            mask &= panel.l2_valid_fraction.fillna(0.0).ge(minimum_l2_fraction)
        else:
            column = source.replace('mark_price', 'mark') + '_source_present'
            if column not in panel:
                return pd.Series(False, index=panel.index)
            mask &= panel[column].fillna(False)
            availability = {'trades': 'trades_feature_available', 'liquidations': 'liquidations_feature_available', 'mark_price': 'mark_feature_available', 'open_interest': 'open_interest_feature_available'}.get(source)
            if availability is not None:
                if availability not in panel:
                    return pd.Series(False, index=panel.index)
                mask &= panel[availability].fillna(False)
            if source == 'trades':
                if 'trade_quality_ready' not in panel:
                    return pd.Series(False, index=panel.index)
                mask &= panel.trade_quality_ready.fillna(False)
                if 'trade_quality_schema_version' not in panel:
                    return pd.Series(False, index=panel.index)
                mask &= panel.trade_quality_schema_version.astype('string').eq(source_quality__TRADE_QUALITY_SCHEMA_VERSION).fillna(False)
    return mask


def gates__panel_source_mask(panel, source):
    if source == 'trades':
        return source_quality__required_source_mask(panel, ('trades',)).fillna(False)
    if source not in gates__CADENCE_READY_COLUMNS:
        raise KeyError(source)
    cadence_column = gates__CADENCE_READY_COLUMNS[source]
    if cadence_column not in panel:
        return pd.Series(False, index=panel.index, dtype=bool)
    base = source_quality__required_source_mask(panel, (source,)).fillna(False)
    return (base & panel[cadence_column].fillna(False).astype(bool)).astype(bool)


def gates__build_hft_state(panel, usable=None, *, source_masks=None, expected_index=gates__SIGNAL_INDEX):
    if usable is not None and source_masks is not None:
        raise ValueError('provide either usable or source_masks, not both')
    frame = panel.reindex(expected_index)
    sources = {item for values in gates__GATE_REQUIRED_SOURCES.values() for item in values}
    if source_masks is None:
        if usable is None:
            source_masks = {source: gates__panel_source_mask(panel, source) for source in sources}
        else:
            source_masks = {source: usable for source in sources}
    aligned_masks = {source: source_masks.get(source, pd.Series(False, index=panel.index, dtype=bool)).reindex(expected_index, fill_value=False).astype(bool) for source in sources}
    gate_masks = {gate: pd.concat([aligned_masks[source] for source in required], axis=1).all(axis=1) for gate, required in gates__GATE_REQUIRED_SOURCES.items()}

    def values(column, mask):
        return frame[column].astype(float).where(mask)
    trade_mask = aligned_masks['trades']
    liquidation_mask = trade_mask & aligned_masks['liquidations']
    mark_mask = aligned_masks['mark_price']
    oi_mask = aligned_masks['open_interest']
    trade_notional = values('trade_notional', trade_mask).clip(lower=1.0)
    flow = gates__causal_robust_z(values('trade_imbalance', trade_mask))
    activity = gates__causal_robust_z(np.log(trade_notional))
    liquidation_ratio = values('liquidation_notional', liquidation_mask).div(trade_notional).mul(1000000.0)
    liquidation = gates__causal_robust_z(np.log1p(liquidation_ratio))
    oi = gates__causal_robust_z(values('oi_change_4h', oi_mask))
    mark_move = gates__causal_robust_z(values('mark_price_return', mark_mask))
    state = pd.DataFrame({'flow_z': flow, 'activity_z': activity, 'liquidation_z': liquidation, 'liquidation_imbalance': frame.liquidation_imbalance.astype(float).fillna(0.0).where(liquidation_mask), 'oi_z': oi, 'mark_move_z': mark_move}, index=expected_index).replace([np.inf, -np.inf], np.nan)
    for gate, mask in gate_masks.items():
        state[gates__gate_usable_column(gate)] = mask
    state[gates__HFT_USABLE_COLUMN] = pd.concat(list(aligned_masks.values()), axis=1).all(axis=1)
    return state


def gates__gate_mask(gate, state, direction):
    signed_flow = direction.mul(state.flow_z)
    signed_liquidation = direction.mul(state.liquidation_imbalance)
    signed_mark_move = direction.mul(state.mark_move_z)
    if gate == 'flow_confirm':
        mask = signed_flow.ge(0.75) & state.activity_z.ge(-0.5)
    elif gate == 'liquidation_confirm':
        mask = state.liquidation_z.ge(0.75) & signed_liquidation.ge(0.5)
    elif gate == 'liquidation_fade':
        mask = state.liquidation_z.ge(0.75) & signed_liquidation.le(-0.5)
    elif gate == 'oi_unwind_fade':
        mask = state.oi_z.le(-0.75) & signed_mark_move.le(-0.5)
    elif gate == 'flow_liquidation_consensus':
        mask = state.liquidation_z.ge(0.25) & signed_flow.ge(0.5) & signed_liquidation.ge(0.25)
    elif gate == 'cascade_reversal':
        mask = state.liquidation_z.ge(1.0) & signed_liquidation.le(-0.25) & signed_mark_move.le(-0.5)
    else:
        raise KeyError(gate)
    usable_column = gates__gate_usable_column(gate)
    usable = state[usable_column].reindex(state.index, fill_value=False).astype(bool) if usable_column in state else pd.Series(False, index=state.index, dtype=bool)
    return (mask & usable).fillna(False)


def gates__episode_gate_admission(gate, hft_states, base_full, *, signal_index=gates__SIGNAL_INDEX):
    frame = gates___target_frame(base_full).reindex(signal_index).fillna(0.0)
    unknown = sorted(set(frame.columns.astype(str)) - set(hft_states))
    if unknown:
        raise ValueError(f'no HFT state for target symbols {unknown}')
    admission = pd.Series(False, index=signal_index, name='hft_admission')
    for symbol in frame.columns.astype(str):
        direction = np.sign(frame[symbol].astype(float))
        selected = frame[symbol].ne(0.0)
        admission |= selected & gates__gate_mask(gate, hft_states[symbol], direction).reindex(signal_index).fillna(False)
    return admission


def hourly1__apply_scope(event, strength, scope):
    if scope not in ('winner6', 'winner3'):
        return event[[scope]].copy()
    valid_strength = strength.where(event.ne(0.0))
    has_event = valid_strength.notna().any(axis=1)
    winner = valid_strength.fillna(-np.inf).idxmax(axis=1)
    selected = pd.DataFrame(0.0, index=event.index, columns=event.columns)
    for column in event.columns:
        mask = has_event & winner.eq(column)
        selected.loc[mask, column] = event.loc[mask, column]
    if selected.abs().sum(axis=1).gt(1.0 + 1e-12).any():
        raise RuntimeError(f'{scope} produced concurrent positions')
    return selected


def hourly1__build_raw_signal(spec, futures, spot, index):
    params = spec.params
    symbols = hourly_ledger__SYMBOLS
    close = pd.DataFrame({symbol: futures[symbol].close.reindex(index) for symbol in symbols}, index=index)
    returns = close.pct_change()
    event = pd.DataFrame(0.0, index=index, columns=symbols)
    strength = pd.DataFrame(np.nan, index=index, columns=symbols)
    if spec.family == 'donchian_breakout':
        window = int(params['window'])
        upper = close.rolling(window, min_periods=window).max().shift(1)
        lower = close.rolling(window, min_periods=window).min().shift(1)
        raw = pd.DataFrame(np.select([close.gt(upper), close.lt(lower)], [1.0, -1.0], default=0.0), index=index, columns=symbols)
        event = raw
        up_distance = close.div(upper).sub(1.0)
        down_distance = lower.div(close).sub(1.0)
        strength = up_distance.where(raw.gt(0.0), down_distance).where(raw.ne(0.0))
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    if spec.warmup_bars > 0:
        event.iloc[:spec.warmup_bars] = 0.0
    strength = strength.where(event.ne(0.0))
    return (event, strength)


def hourly1__causal_beta(left, right, window):
    covariance = left.rolling(window, min_periods=window // 2).cov(right)
    variance = right.rolling(window, min_periods=window // 2).var()
    return covariance.div(variance.replace(0.0, np.nan)).shift(1).clip(0.5, 1.5)


def hourly1__causal_robust_z(series, window):
    past = series.shift(1)
    minimum = max(30, window // 2)
    median = past.rolling(window, min_periods=minimum).median()
    mad = past.sub(median).abs().rolling(window, min_periods=minimum).median() * 1.4826
    return series.sub(median).div(mad.clip(lower=1e-12)).replace([np.inf, -np.inf], np.nan)


def hourly1__hold_standalone(events, bars):
    raw = events.fillna(0.0).to_numpy(dtype=float)
    output = np.zeros_like(raw)
    active_column = -1
    state = 0.0
    remaining = 0
    for row in range(len(raw)):
        triggered = np.flatnonzero(raw[row] != 0.0)
        if len(triggered) > 1:
            raise RuntimeError('Standalone event contains concurrent entries')
        if len(triggered) == 1:
            active_column = int(triggered[0])
            state = float(np.sign(raw[row, active_column]))
            remaining = bars
        if remaining > 0 and active_column >= 0:
            output[row, active_column] = state
            remaining -= 1
        else:
            active_column = -1
            state = 0.0
    return pd.DataFrame(output, index=events.index, columns=events.columns)


def hourly10___map_previous_day(daily, history_days, index):
    score = hourly1__causal_robust_z(daily, history_days).shift(1)
    dates = index.floor('1D')
    return pd.Series(score.reindex(dates).to_numpy(), index=index)


def hourly10___map_previous_value(daily, index):
    dates = index.floor('1D')
    return pd.Series(daily.shift(1).reindex(dates).to_numpy(), index=index)


def hourly10__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    p = spec.params
    history_days = int(p['history_days'])
    scheduled = index.hour == int(p['entry_hour'])
    daily = frame.resample('1D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'quote_volume': 'sum'})
    daily_return = np.log(daily.close.div(daily.open))
    event = pd.Series(0.0, index=index)
    if spec.family == 'previous_day_return':
        score = hourly10___map_previous_day(daily_return, history_days, index)
        valid = scheduled & score.abs().ge(float(p['entry_z']))
        direction = np.sign(score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'previous_day_range':
        daily_range = np.log(daily.high.div(daily.low).clip(lower=1.0))
        range_score = hourly10___map_previous_day(daily_range, history_days, index)
        previous_direction = np.sign(hourly10___map_previous_value(daily_return, index))
        valid = scheduled & range_score.ge(float(p['entry_z']))
        direction = previous_direction
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid & direction.ne(0.0), 0.0)
    elif spec.family == 'previous_day_flow':
        signed_quote = frame.taker_imbalance.mul(frame.quote_volume).resample('1D').sum()
        total_quote = frame.quote_volume.resample('1D').sum()
        daily_flow = signed_quote.div(total_quote.replace(0.0, np.nan))
        score = hourly10___map_previous_day(daily_flow, history_days, index)
        valid = scheduled & score.abs().ge(float(p['entry_z']))
        direction = np.sign(score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'previous_day_oi':
        daily_oi = frame.sum_open_interest.resample('1D').last()
        daily_oi_change = np.log(daily_oi.clip(lower=1e-12)).diff()
        oi_score = hourly10___map_previous_day(daily_oi_change, history_days, index)
        price_score = hourly10___map_previous_day(daily_return, history_days, index)
        valid = scheduled & oi_score.abs().ge(float(p['oi_z'])) & price_score.abs().ge(float(p['price_z'])) & np.sign(oi_score).eq(np.sign(price_score))
        direction = np.sign(price_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(p['hold'])).clip(-1.0, 1.0)


def hourly2__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    params = spec.params
    log_price = np.log(frame.close)
    event = pd.Series(0.0, index=index)
    if spec.family == 'oi_price_regime':
        lookback = int(params['lookback'])
        price_score = hourly1__causal_robust_z(log_price.diff(lookback), int(params['history']))
        oi_score = hourly1__causal_robust_z(np.log(frame.sum_open_interest).diff(lookback), int(params['history']))
        price_extreme = price_score.abs().ge(float(params['price_z']))
        if params['mode'] == 'build_continuation':
            valid = price_extreme & oi_score.abs().ge(float(params['oi_z'])) & np.sign(price_score).eq(np.sign(oi_score))
            event = np.sign(price_score).where(valid, 0.0)
        else:
            valid = price_extreme & oi_score.le(-float(params['oi_z']))
            event = (-np.sign(price_score)).where(valid, 0.0)
    elif spec.family == 'taker_flow':
        history = int(params['history'])
        flow_score = hourly1__causal_robust_z(frame.taker_imbalance, history)
        price_score = hourly1__causal_robust_z(log_price.diff(int(params['lookback'])), history)
        valid = flow_score.abs().ge(float(params['flow_z'])) & price_score.abs().ge(float(params['price_z'])) & np.sign(flow_score).eq(np.sign(price_score))
        direction = np.sign(flow_score)
        if params['mode'] == 'exhaustion_reversal':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'volume_absorption':
        history = int(params['history'])
        volume_score = hourly1__causal_robust_z(np.log1p(frame.quote_volume), history)
        flow_score = hourly1__causal_robust_z(frame.taker_imbalance, history)
        price_score = hourly1__causal_robust_z(log_price.diff(int(params['lookback'])), history)
        pressure = volume_score.ge(float(params['volume_z'])) & flow_score.abs().ge(float(params['flow_z'])) & price_score.abs().ge(float(params['price_z']))
        same = np.sign(flow_score).eq(np.sign(price_score))
        if params['mode'] == 'pressure_continuation':
            event = np.sign(flow_score).where(pressure & same, 0.0)
        else:
            event = np.sign(price_score).where(pressure & ~same, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    selected = pd.DataFrame({symbol: event}, index=index)
    return hourly1__hold_standalone(selected, int(params['hold'])).clip(-1.0, 1.0)


def hourly3__market_benchmark(frames, index, lookback):
    moves = pd.DataFrame({symbol: np.log(frames[symbol].close.reindex(index)).diff(lookback) for symbol in hourly_ledger__SYMBOLS}, index=index)
    return {symbol: moves.drop(columns=symbol).median(axis=1, skipna=False) for symbol in hourly_ledger__SYMBOLS}


def hourly3__raw_event(spec, frames, index, mark=None):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    params = spec.params
    log_price = np.log(frame.close)
    event = pd.Series(0.0, index=index)
    if spec.family == 'trend_pullback':
        history = int(params['history'])
        trend_move = log_price.diff(int(params['trend_lookback']))
        pullback_move = log_price.diff(int(params['pullback_lookback']))
        trend_score = hourly1__causal_robust_z(trend_move, history)
        pullback_score = hourly1__causal_robust_z(pullback_move, history)
        valid = trend_score.abs().ge(float(params['trend_z'])) & pullback_score.abs().ge(float(params['pullback_z'])) & np.sign(trend_score).ne(np.sign(pullback_score))
        event = np.sign(trend_score).where(valid, 0.0)
    elif spec.family == 'compression_breakout':
        history = int(params['history'])
        returns = log_price.diff()
        realized = returns.rolling(int(params['vol_window']), min_periods=int(params['vol_window'])).std()
        compression = hourly1__causal_robust_z(np.log(realized.clip(lower=1e-12)), history).shift(1)
        hourly_range = np.log(frame.high.div(frame.low).clip(lower=1.0))
        range_score = hourly1__causal_robust_z(hourly_range, history)
        channel = int(params['channel'])
        upper = frame.high.rolling(channel, min_periods=channel).max().shift(1)
        lower = frame.low.rolling(channel, min_periods=channel).min().shift(1)
        compressed = compression.le(float(params['compression_z']))
        expanded = range_score.ge(float(params['range_z']))
        event = pd.Series(np.select([compressed & expanded & frame.close.gt(upper), compressed & expanded & frame.close.lt(lower)], [1.0, -1.0], default=0.0), index=index)
    elif spec.family == 'wick_rejection':
        history = int(params['history'])
        span = frame.high.sub(frame.low).replace(0.0, np.nan)
        lower_wick = frame[['open', 'close']].min(axis=1).sub(frame.low).div(span)
        upper_wick = frame.high.sub(frame[['open', 'close']].max(axis=1)).div(span)
        close_location = frame.close.sub(frame.low).div(span)
        range_score = hourly1__causal_robust_z(np.log(frame.high.div(frame.low).clip(lower=1.0)), history)
        volume_score = hourly1__causal_robust_z(np.log1p(frame.quote_volume), history)
        base = range_score.ge(float(params['range_z'])) & volume_score.ge(float(params['volume_z']))
        location = float(params['close_location'])
        event = pd.Series(np.select([base & lower_wick.ge(float(params['wick_share'])) & close_location.ge(location), base & upper_wick.ge(float(params['wick_share'])) & close_location.le(1.0 - location)], [1.0, -1.0], default=0.0), index=index)
    elif spec.family == 'relative_strength':
        lookback = int(params['lookback'])
        move = log_price.diff(lookback)
        benchmark = hourly3__market_benchmark(frames, index, lookback)[symbol]
        beta = hourly1__causal_beta(move, benchmark, int(params['history']))
        residual = move.sub(beta.mul(benchmark))
        score = hourly1__causal_robust_z(residual, int(params['history']))
        valid = score.abs().ge(float(params['entry_z']))
        direction = -np.sign(score)
        if params['mode'] == 'continuation':
            direction = np.sign(score)
            valid &= np.sign(move).eq(np.sign(score))
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    selected = pd.DataFrame({symbol: event}, index=index)
    return hourly1__hold_standalone(selected, int(params['hold'])).clip(-1.0, 1.0)


def hourly4__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    params = spec.params
    history = int(params['history'])
    log_price = np.log(frame.close)
    event = pd.Series(0.0, index=index)
    if spec.family == 'failed_breakout':
        window = int(params['window'])
        upper = frame.high.rolling(window, min_periods=window).max().shift(1)
        lower = frame.low.rolling(window, min_periods=window).min().shift(1)
        span = frame.high.sub(frame.low).replace(0.0, np.nan)
        close_location = frame.close.sub(frame.low).div(span)
        range_score = hourly1__causal_robust_z(np.log(frame.high.div(frame.low).clip(lower=1.0)), history)
        penetration = float(params['penetration'])
        location = float(params['close_location'])
        base = range_score.ge(float(params['range_z']))
        upper_fail = base & frame.high.ge(upper.mul(1.0 + penetration)) & frame.close.lt(upper) & close_location.le(location)
        lower_fail = base & frame.low.le(lower.mul(1.0 - penetration)) & frame.close.gt(lower) & close_location.ge(1.0 - location)
        event = pd.Series(np.select([lower_fail, upper_fail], [1.0, -1.0], default=0.0), index=index)
    elif spec.family == 'efficiency_regime':
        lookback = int(params['lookback'])
        one_bar = log_price.diff()
        net = log_price.diff(lookback)
        path = one_bar.abs().rolling(lookback, min_periods=lookback).sum()
        efficiency = net.abs().div(path.replace(0.0, np.nan))
        if params['mode'] == 'trend':
            move_score = hourly1__causal_robust_z(net, history)
            valid = efficiency.ge(float(params['efficiency'])) & move_score.abs().ge(float(params['move_z']))
            event = np.sign(net).where(valid, 0.0)
        else:
            shock = hourly1__causal_robust_z(one_bar, history)
            valid = efficiency.le(float(params['efficiency'])) & shock.abs().ge(float(params['move_z']))
            event = (-np.sign(shock)).where(valid, 0.0)
    elif spec.family == 'liquidity_shock':
        lookback = int(params['lookback'])
        move = log_price.diff(lookback)
        impact = move.abs().div(frame.quote_volume.clip(lower=1.0))
        liquidity_score = hourly1__causal_robust_z(np.log(impact.clip(lower=1e-18)), history)
        price_score = hourly1__causal_robust_z(move, history)
        valid = liquidity_score.ge(float(params['liquidity_z'])) & price_score.abs().ge(float(params['price_z']))
        direction = -np.sign(price_score)
        if params['mode'] == 'continuation':
            direction = np.sign(price_score)
        event = direction.where(valid, 0.0)
    elif spec.family == 'trade_intensity':
        size_score = hourly1__causal_robust_z(np.log(frame.average_trade_quote.clip(lower=1e-12)), history)
        count_score = hourly1__causal_robust_z(np.log1p(frame.trades), history)
        flow_score = hourly1__causal_robust_z(frame.taker_imbalance, history)
        price_score = hourly1__causal_robust_z(log_price.diff(int(params['lookback'])), history)
        aligned = np.sign(flow_score).eq(np.sign(price_score))
        common_valid = flow_score.abs().ge(float(params['flow_z'])) & price_score.abs().ge(float(params['price_z']))
        mode = str(params['mode'])
        if mode == 'large_continue':
            valid = common_valid & aligned & size_score.ge(float(params['size_z']))
            direction = np.sign(price_score)
        elif mode == 'large_revert':
            valid = common_valid & aligned & size_score.ge(float(params['size_z']))
            direction = -np.sign(price_score)
        elif mode == 'burst_continue':
            valid = common_valid & aligned & count_score.ge(float(params['count_z']))
            direction = np.sign(price_score)
        elif mode == 'retail_revert':
            valid = common_valid & aligned & count_score.ge(float(params['count_z'])) & size_score.le(-float(params['size_z']))
            direction = -np.sign(price_score)
        elif mode == 'block_fade':
            valid = common_valid & aligned & size_score.ge(float(params['size_z'])) & count_score.le(float(params['count_z']))
            direction = -np.sign(flow_score)
        else:
            raise KeyError(mode)
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(params['hold'])).clip(-1.0, 1.0)


def hourly5___daily_key(index):
    return index.normalize()


def hourly5__event_robust_z(series, events):
    observed = series.dropna()
    past = observed.shift(1)
    minimum = max(20, events // 2)
    median = past.rolling(events, min_periods=minimum).median()
    mad = past.sub(median).abs().rolling(events, min_periods=minimum).median() * 1.4826
    score = observed.sub(median).div(mad.clip(lower=1e-12)).replace([np.inf, -np.inf], np.nan)
    return score.reindex(series.index)


def hourly5__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    params = spec.params
    log_price = np.log(frame.close)
    day = hourly5___daily_key(index)
    event = pd.Series(0.0, index=index)
    if spec.family == 'utc_opening_range':
        range_hours = int(params['range_hours'])
        opening = frame.loc[index.hour < range_hours]
        opening_day = opening.index.normalize()
        high_map = opening.high.groupby(opening_day).max()
        low_map = opening.low.groupby(opening_day).min()
        upper = pd.Series(day.map(high_map), index=index, dtype=float)
        lower = pd.Series(day.map(low_map), index=index, dtype=float)
        move = log_price.diff(range_hours)
        score = hourly1__causal_robust_z(move, int(params['history']))
        scheduled = index.hour == int(params['decision_hour'])
        valid = scheduled & score.abs().ge(float(params['move_z']))
        direction = pd.Series(np.select([frame.close.gt(upper), frame.close.lt(lower)], [1.0, -1.0], default=0.0), index=index)
        if params['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid & direction.ne(0.0), 0.0)
    elif spec.family == 'session_impulse':
        start_hour = int(params['start_hour'])
        decision_hour = int(params['decision_hour'])
        starts = frame.open.loc[index.hour == start_hour]
        start_map = starts.groupby(starts.index.normalize()).first()
        start_price = pd.Series(day.map(start_map), index=index, dtype=float)
        impulse = np.log(frame.close.div(start_price)).where(index.hour == decision_hour)
        score = hourly5__event_robust_z(impulse, int(params['events']))
        direction = np.sign(score)
        if params['mode'] == 'reversion':
            direction = -direction
        event = direction.where(score.abs().ge(float(params['entry_z'])), 0.0)
    elif spec.family == 'day_range_position':
        day_high = frame.high.groupby(day).cummax()
        day_low = frame.low.groupby(day).cummin()
        span = day_high.sub(day_low).replace(0.0, np.nan)
        location = frame.close.sub(day_low).div(span)
        day_range = np.log(day_high.div(day_low).clip(lower=1.0))
        range_score = hourly1__causal_robust_z(day_range, int(params['history']))
        scheduled = index.hour == int(params['decision_hour'])
        extreme = float(params['location'])
        direction = pd.Series(np.select([location.ge(extreme), location.le(1.0 - extreme)], [1.0, -1.0], default=0.0), index=index)
        if params['mode'] == 'reversion':
            direction = -direction
        valid = scheduled & range_score.ge(float(params['range_z']))
        event = direction.where(valid & direction.ne(0.0), 0.0)
    elif spec.family == 'weekday_event':
        move = log_price.diff(int(params['lookback']))
        score = hourly1__causal_robust_z(move, int(params['history']))
        scheduled = pd.Series(index.dayofweek, index=index).isin(params['weekdays']) & (index.hour == int(params['hour']))
        valid = scheduled & score.abs().ge(float(params['move_z']))
        direction = np.sign(score)
        if params['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(params['hold'])).clip(-1.0, 1.0)


def hourly6___moves(frames, index, lookback):
    return pd.DataFrame({symbol: np.log(frames[symbol].close.reindex(index)).diff(lookback) for symbol in hourly_ledger__SYMBOLS}, index=index)


def hourly6__raw_event(spec, frames, index):
    p = spec.params
    symbol = spec.scope
    lookback = int(p['lookback'])
    history = int(p['history'])
    moves = hourly6___moves(frames, index, lookback)
    target_move = moves[symbol]
    others = moves.drop(columns=symbol)
    market = others.median(axis=1, skipna=False)
    event = pd.Series(0.0, index=index)
    if spec.family == 'market_catchup':
        market_score = hourly1__causal_robust_z(market, history)
        beta = hourly1__causal_beta(target_move, market, history)
        residual = target_move.sub(beta.mul(market))
        residual_score = hourly1__causal_robust_z(residual, history)
        valid = market_score.abs().ge(float(p['market_z'])) & residual_score.abs().ge(float(p['residual_z'])) & np.sign(residual_score).ne(np.sign(market_score))
        event = np.sign(market_score).where(valid, 0.0)
    elif spec.family == 'leader_transfer':
        leader = 'ETHUSDT' if symbol == 'BTCUSDT' else 'BTCUSDT'
        leader_move = moves[leader]
        leader_score = hourly1__causal_robust_z(leader_move, history)
        target_score = hourly1__causal_robust_z(target_move, history)
        underreacted = target_score.abs().le(float(p['target_z'])) | np.sign(target_score).ne(np.sign(leader_score))
        valid = leader_score.abs().ge(float(p['leader_z'])) & underreacted
        direction = np.sign(leader_score)
        if p['mode'] == 'fade':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'dispersion_state':
        dispersion = moves.std(axis=1)
        dispersion_score = hourly1__causal_robust_z(np.log(dispersion.clip(lower=1e-12)), history)
        residual = target_move.sub(moves.median(axis=1))
        residual_score = hourly1__causal_robust_z(residual, history)
        valid = dispersion_score.ge(float(p['dispersion_z'])) & residual_score.abs().ge(float(p['residual_z']))
        direction = -np.sign(residual_score)
        if p['mode'] == 'continuation':
            direction = np.sign(residual_score)
        event = direction.where(valid, 0.0)
    elif spec.family == 'correlation_catchup':
        hourly_target = np.log(frames[symbol].close.reindex(index)).diff()
        hourly_market = pd.DataFrame({name: np.log(frames[name].close.reindex(index)).diff() for name in hourly_ledger__SYMBOLS if name != symbol}).median(axis=1)
        window = int(p['corr_window'])
        correlation = hourly_target.rolling(window, min_periods=window // 2).corr(hourly_market).shift(1)
        beta = hourly1__causal_beta(target_move, market, history)
        residual_score = hourly1__causal_robust_z(target_move.sub(beta.mul(market)), history)
        valid = correlation.ge(float(p['min_corr'])) & residual_score.abs().ge(float(p['residual_z']))
        event = (-np.sign(residual_score)).where(valid, 0.0)
    elif spec.family == 'market_breadth':
        positive = others.gt(0.0).mean(axis=1)
        threshold = float(p['breadth'])
        market_direction = pd.Series(np.select([positive.ge(threshold), positive.le(1.0 - threshold)], [1.0, -1.0], default=0.0), index=index)
        target_score = hourly1__causal_robust_z(target_move, history)
        valid = market_direction.ne(0.0)
        if p['mode'] == 'catchup':
            valid &= target_score.abs().le(float(p['move_z'])) | np.sign(target_score).ne(market_direction)
        else:
            valid &= target_score.abs().ge(float(p['move_z'])) & np.sign(target_score).eq(market_direction)
        event = market_direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(p['hold'])).clip(-1.0, 1.0)


def hourly7__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    p = spec.params
    log_price = np.log(frame.close)
    returns = log_price.diff()
    history = int(p['history'])
    event = pd.Series(0.0, index=index)
    if spec.family == 'return_streak':
        run_length = int(p['run_length'])
        signed = np.sign(returns)
        run_sum = signed.rolling(run_length, min_periods=run_length).sum()
        move_score = hourly1__causal_robust_z(log_price.diff(run_length), history)
        valid = run_sum.abs().eq(run_length) & move_score.abs().ge(float(p['move_z']))
        direction = np.sign(run_sum)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'return_autocorrelation':
        window = int(p['window'])
        autocorrelation = returns.rolling(window, min_periods=window // 2).corr(returns.shift(1)).shift(1)
        move_score = hourly1__causal_robust_z(returns, history)
        threshold = float(p['correlation'])
        if p['mode'] == 'persistence':
            valid = autocorrelation.ge(threshold)
            direction = np.sign(move_score)
        else:
            valid = autocorrelation.le(-threshold)
            direction = -np.sign(move_score)
        valid &= move_score.abs().ge(float(p['move_z']))
        event = direction.where(valid, 0.0)
    elif spec.family == 'semivariance_tail':
        window = int(p['window'])
        past = returns.shift(1)
        up = past.clip(lower=0.0).pow(2).rolling(window, min_periods=window // 2).mean()
        down = past.clip(upper=0.0).pow(2).rolling(window, min_periods=window // 2).mean()
        imbalance = np.log(up.clip(lower=1e-18).div(down.clip(lower=1e-18)))
        move_score = hourly1__causal_robust_z(returns, history)
        threshold = float(np.log(float(p['ratio'])))
        dominant_tail = np.sign(imbalance)
        valid = imbalance.abs().ge(threshold) & move_score.abs().ge(float(p['move_z'])) & np.sign(move_score).eq(dominant_tail)
        direction = np.sign(move_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'body_pressure':
        window = int(p['window'])
        span = frame.high.sub(frame.low).replace(0.0, np.nan)
        body = frame.close.sub(frame.open).div(span).clip(-1.0, 1.0)
        pressure = body.rolling(window, min_periods=window).mean()
        pressure_score = hourly1__causal_robust_z(pressure, history)
        valid = pressure_score.abs().ge(float(p['pressure_z']))
        direction = np.sign(pressure_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'volatility_direction_coupling':
        window = int(p['window'])
        coupling = returns.rolling(window, min_periods=window // 2).corr(returns.abs()).shift(1)
        move_score = hourly1__causal_robust_z(returns, history)
        tail_direction = np.sign(coupling)
        valid = coupling.abs().ge(float(p['coupling'])) & move_score.abs().ge(float(p['move_z'])) & np.sign(move_score).eq(tail_direction)
        direction = np.sign(move_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    targets = hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(p['hold']))
    return targets.clip(-1.0, 1.0)


def hourly8__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    p = spec.params
    log_price = np.log(frame.close)
    returns = log_price.diff()
    event = pd.Series(0.0, index=index)
    if spec.family == 'ema_spread':
        fast = log_price.ewm(span=int(p['fast']), adjust=False).mean()
        slow = log_price.ewm(span=int(p['slow']), adjust=False).mean()
        score = hourly1__causal_robust_z(fast.sub(slow), int(p['history']))
        valid = score.abs().ge(float(p['entry_z']))
        direction = np.sign(score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'rsi_state':
        window = int(p['window'])
        gains = returns.clip(lower=0.0).rolling(window, min_periods=window).mean()
        losses = -returns.clip(upper=0.0).rolling(window, min_periods=window).mean()
        rsi = 100.0 - 100.0 / (1.0 + gains.div(losses.replace(0.0, np.nan)))
        boundary = float(p['boundary'])
        direction = pd.Series(np.select([rsi.ge(boundary), rsi.le(100.0 - boundary)], [1.0, -1.0], default=0.0), index=index)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(direction.ne(0.0), 0.0)
    elif spec.family == 'keltner_channel':
        center_window = int(p['center'])
        atr_window = int(p['atr_window'])
        center = frame.close.ewm(span=center_window, adjust=False).mean().shift(1)
        previous_close = frame.close.shift(1)
        true_range = pd.concat([frame.high.sub(frame.low), frame.high.sub(previous_close).abs(), frame.low.sub(previous_close).abs()], axis=1).max(axis=1)
        atr = true_range.rolling(atr_window, min_periods=atr_window).mean().shift(1)
        width = float(p['width'])
        direction = pd.Series(np.select([frame.close.ge(center.add(width * atr)), frame.close.le(center.sub(width * atr))], [1.0, -1.0], default=0.0), index=index)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(direction.ne(0.0), 0.0)
    elif spec.family == 'stochastic_location':
        window = int(p['window'])
        prior_high = frame.high.shift(1).rolling(window, min_periods=window).max()
        prior_low = frame.low.shift(1).rolling(window, min_periods=window).min()
        location = frame.close.sub(prior_low).div(prior_high.sub(prior_low).replace(0.0, np.nan))
        tail = float(p['tail'])
        direction = pd.Series(np.select([location.ge(1.0 - tail), location.le(tail)], [1.0, -1.0], default=0.0), index=index)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(direction.ne(0.0), 0.0)
    elif spec.family == 'momentum_acceleration':
        fast = log_price.diff(int(p['fast']))
        slow = log_price.diff(int(p['slow']))
        acceleration = fast.sub(slow.mul(float(p['fast']) / float(p['slow'])))
        score = hourly1__causal_robust_z(acceleration, int(p['history']))
        valid = score.abs().ge(float(p['accel_z']))
        direction = np.sign(score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(p['hold'])).clip(-1.0, 1.0)


def hourly9__raw_event(spec, frames, index):
    symbol = spec.scope
    frame = frames[symbol].reindex(index)
    p = spec.params
    lookback = int(p['lookback'])
    history = int(p['history'])
    log_price = np.log(frame.close)
    price_score = hourly1__causal_robust_z(log_price.diff(lookback), history)
    event = pd.Series(0.0, index=index)
    if spec.family == 'oi_price_divergence':
        oi_score = hourly1__causal_robust_z(np.log(frame.sum_open_interest.clip(lower=1e-12)).diff(lookback), history)
        valid = price_score.abs().ge(float(p['price_z'])) & oi_score.abs().ge(float(p['oi_z'])) & np.sign(price_score).ne(np.sign(oi_score))
        direction = np.sign(price_score) if p['mode'] == 'follow_price' else np.sign(oi_score)
        event = direction.where(valid, 0.0)
    elif spec.family == 'flow_price_divergence':
        flow = frame.taker_imbalance.rolling(lookback, min_periods=lookback).mean()
        flow_score = hourly1__causal_robust_z(flow, history)
        valid = flow_score.abs().ge(float(p['flow_z'])) & price_score.abs().ge(float(p['price_z'])) & np.sign(flow_score).ne(np.sign(price_score))
        direction = np.sign(flow_score) if p['mode'] == 'follow_flow' else np.sign(price_score)
        event = direction.where(valid, 0.0)
    elif spec.family == 'oi_flow_confirmation':
        oi_score = hourly1__causal_robust_z(np.log(frame.sum_open_interest.clip(lower=1e-12)).diff(lookback), history)
        flow = frame.taker_imbalance.rolling(lookback, min_periods=lookback).mean()
        flow_score = hourly1__causal_robust_z(flow, history)
        valid = oi_score.abs().ge(float(p['oi_z'])) & flow_score.abs().ge(float(p['flow_z'])) & np.sign(oi_score).eq(np.sign(flow_score))
        direction = np.sign(flow_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    elif spec.family == 'turnover_flow':
        turnover = frame.quote_volume.div(frame.sum_open_interest_value.clip(lower=1.0))
        turnover_score = hourly1__causal_robust_z(np.log(turnover.clip(lower=1e-18)), history)
        flow = frame.taker_imbalance.rolling(lookback, min_periods=lookback).mean()
        flow_score = hourly1__causal_robust_z(flow, history)
        valid = turnover_score.ge(float(p['turnover_z'])) & flow_score.abs().ge(float(p['flow_z'])) & price_score.abs().ge(float(p['price_z'])) & np.sign(flow_score).eq(np.sign(price_score))
        direction = np.sign(flow_score)
        if p['mode'] == 'reversion':
            direction = -direction
        event = direction.where(valid, 0.0)
    else:
        raise KeyError(spec.family)
    event = event.fillna(0.0)
    event.iloc[:spec.warmup_bars] = 0.0
    return hourly1__hold_standalone(pd.DataFrame({symbol: event}, index=index), int(p['hold'])).clip(-1.0, 1.0)


def flow15__historical_zscore(values, window, minimum=None):
    min_periods = minimum if minimum is not None else max(32, window // 2)
    mean = values.shift(1).rolling(window, min_periods=min_periods).mean()
    std = values.shift(1).rolling(window, min_periods=min_periods).std().replace(0.0, np.nan)
    return values.sub(mean).div(std)


def flow15__rolling_flow_pressure(micro, window):
    buy = micro['taker_buy_quote_volume'].rolling(window, min_periods=window).sum()
    total = micro['quote_volume'].rolling(window, min_periods=window).sum()
    return 2.0 * buy.div(total.replace(0.0, np.nan)) - 1.0


def states__hold_signal(event, bars):
    values = event.fillna(0).to_numpy(dtype=float)
    out = np.zeros(len(values), dtype=float)
    state = 0.0
    remaining = 0
    for i, value in enumerate(values):
        if value != 0:
            state = float(np.sign(value))
            remaining = bars
        if remaining > 0:
            out[i] = state
            remaining -= 1
        else:
            state = 0.0
    return pd.Series(out, index=event.index)


def bars15__hold_matrix(events, bars):
    return pd.DataFrame({column: states__hold_signal(events[column], bars) for column in events.columns}, index=events.index)


def flow15__build_signal(spec, features, micro, age):
    params = spec.params
    close = features['close']
    signal = pd.DataFrame(0.0, index=close.index, columns=universe3__SYMBOLS)
    if spec.family == 'kline_taker_pressure':
        pressure = flow15__rolling_flow_pressure(micro, int(params['window']))
        event = np.sign(pressure).where(pressure.abs() >= float(params['threshold']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'metrics_taker_ratio':
        ratio = np.log(micro['sum_taker_long_short_vol_ratio'].clip(lower=1e-09))
        smoothed = ratio.rolling(int(params['window']), min_periods=int(params['window'])).mean()
        zscore = flow15__historical_zscore(smoothed, 672, 336)
        event = np.sign(zscore).where(zscore.abs() >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'oi_price_regime':
        lookback = int(params['lookback'])
        oi_change = micro['sum_open_interest_value'].pct_change(lookback)
        oi_z = flow15__historical_zscore(oi_change, 672, 336)
        direction = np.sign(close.pct_change(lookback))
        threshold = float(params['z'])
        if params['mode'] == 'expansion_continuation':
            event = direction.where(oi_z >= threshold, 0.0)
        else:
            event = -direction.where(oi_z <= -threshold, 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_absorption_reversal':
        window = int(params['window'])
        pressure = flow15__rolling_flow_pressure(micro, window)
        net = close.pct_change(window)
        travelled = close.pct_change().abs().rolling(window, min_periods=window).sum()
        efficiency = net.abs().div(travelled.replace(0.0, np.nan))
        event = -np.sign(pressure).where(pressure.abs() >= float(params['pressure']), 0.0).where(efficiency <= float(params['max_efficiency']), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_oi_agreement':
        window = int(params['window'])
        pressure = flow15__rolling_flow_pressure(micro, window)
        price_direction = np.sign(close.pct_change(window))
        oi_change = micro['sum_open_interest_value'].pct_change(window)
        oi_z = flow15__historical_zscore(oi_change, 672, 336)
        direction = np.sign(pressure)
        event = direction.where((pressure.abs() >= float(params['pressure'])) & direction.eq(price_direction) & (oi_z >= float(params['oi_z'])), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'average_trade_size_shock':
        log_size = np.log1p(micro['average_trade_quote'])
        zscore = flow15__historical_zscore(log_size, int(params['z_window']))
        direction = np.sign(flow15__rolling_flow_pressure(micro, 4))
        event = direction.where(zscore >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    else:
        raise KeyError(spec.family)
    return signal.where(age.ge(spec.warmup_bars), 0.0).fillna(0.0).clip(-1.0, 1.0)


def states__state_signal(index, long_entry, short_entry, long_exit, short_exit, reset=None):
    out = np.zeros(len(index), dtype=np.float64)
    state = 0.0
    le = long_entry.fillna(False).to_numpy()
    se = short_entry.fillna(False).to_numpy()
    lx = long_exit.fillna(False).to_numpy()
    sx = short_exit.fillna(False).to_numpy()
    rr = reset.fillna(False).to_numpy() if reset is not None else np.zeros(len(index), bool)
    for i in range(len(out)):
        if rr[i]:
            state = 0.0
        if state > 0 and lx[i]:
            state = 0.0
        elif state < 0 and sx[i]:
            state = 0.0
        if state == 0:
            if le[i] and (not se[i]):
                state = 1.0
            elif se[i] and (not le[i]):
                state = -1.0
        out[i] = state
    return pd.Series(out, index=index)


def bars15__build_signal_matrix(spec, features, age):
    params = spec.params
    close = features['close']
    high = features['high']
    low = features['low']
    open_ = features['open']
    volume = features['volume']
    signal = pd.DataFrame(0.0, index=close.index, columns=universe3__SYMBOLS)
    if spec.family == 'micro_breakout':
        window = int(params['window'])
        prior_high = high.shift(1).rolling(window, min_periods=window).max()
        prior_low = low.shift(1).rolling(window, min_periods=window).min()
        event = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        event[close > prior_high] = 1.0
        event[close < prior_low] = -1.0
        if int(params['trend']):
            fast = close.ewm(span=max(4, window // 4), adjust=False).mean()
            slow = close.ewm(span=max(16, window), adjust=False).mean()
            direction = np.sign(fast - slow)
            event = event.where(event.eq(direction), 0.0)
        signal = bars15__hold_matrix(event, int(params['hold']))
    elif spec.family == 'wick_reversal':
        bar_range = (high - low).replace(0.0, np.nan)
        range_fraction = bar_range.div(open_).replace([np.inf, -np.inf], np.nan)
        threshold = range_fraction.shift(1).rolling(672, min_periods=336).quantile(float(params['range_q']))
        upper_wick = (high - np.maximum(open_, close)).div(bar_range)
        lower_wick = (np.minimum(open_, close) - low).div(bar_range)
        event = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        event[(range_fraction > threshold) & (lower_wick > float(params['wick'])) & (close > open_)] = 1.0
        event[(range_fraction > threshold) & (upper_wick > float(params['wick'])) & (close < open_)] = -1.0
        signal = bars15__hold_matrix(event, int(params['hold']))
    elif spec.family == 'micro_reversion':
        window = int(params['window'])
        mean = close.rolling(window, min_periods=window).mean()
        std = close.rolling(window, min_periods=window).std().replace(0.0, np.nan)
        zscore = (close - mean).div(std)
        event = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        event[zscore < -float(params['entry'])] = 1.0
        event[zscore > float(params['entry'])] = -1.0
        signal = bars15__hold_matrix(event, int(params['hold']))
    elif spec.family == 'micro_ema_trend':
        fast = close.ewm(span=int(params['fast']), adjust=False).mean()
        slow = close.ewm(span=int(params['slow']), adjust=False).mean()
        signal = np.sign(fast - slow).astype(float)
    elif spec.family == 'btc_lead_catchup':
        lookback = int(params['lookback'])
        alt = f"{params['alt']}USDT"
        ret = close.pct_change()
        beta = ret[alt].shift(1).rolling(672, min_periods=336).cov(ret['BTCUSDT'].shift(1))
        beta = beta.div(ret['BTCUSDT'].shift(1).rolling(672, min_periods=336).var().replace(0.0, np.nan)).clip(0.2, 2.0)
        btc_move = close['BTCUSDT'].pct_change(lookback)
        alt_move = close[alt].pct_change(lookback)
        btc_sigma = btc_move.shift(1).rolling(672, min_periods=336).std()
        residual = alt_move - beta * btc_move
        residual_sigma = residual.shift(1).rolling(672, min_periods=336).std()
        event = pd.Series(0.0, index=close.index)
        threshold = float(params['z'])
        event[(btc_move > threshold * btc_sigma) & (residual < -0.5 * residual_sigma)] = 1.0
        event[(btc_move < -threshold * btc_sigma) & (residual > 0.5 * residual_sigma)] = -1.0
        signal[alt] = states__hold_signal(event, int(params['hold']))
    elif spec.family == 'state_breakout':
        entry_window = int(params['entry'])
        exit_window = int(params['exit'])
        upper = high.shift(1).rolling(entry_window, min_periods=entry_window).max()
        lower = low.shift(1).rolling(entry_window, min_periods=entry_window).min()
        exit_upper = high.shift(1).rolling(exit_window, min_periods=exit_window).max()
        exit_lower = low.shift(1).rolling(exit_window, min_periods=exit_window).min()
        fast = close.ewm(span=max(4, entry_window // 4), adjust=False).mean()
        slow = close.ewm(span=max(16, entry_window), adjust=False).mean()
        for symbol in universe3__SYMBOLS:
            long_entry = close[symbol] > upper[symbol]
            short_entry = close[symbol] < lower[symbol]
            if int(params['trend']):
                long_entry &= fast[symbol] > slow[symbol]
                short_entry &= fast[symbol] < slow[symbol]
            signal[symbol] = states__state_signal(close.index, long_entry, short_entry, close[symbol] < exit_lower[symbol], close[symbol] > exit_upper[symbol], reset=age.eq(1) | age.eq(spec.warmup_bars))
    elif spec.family == 'ema_alignment':
        fast = close.ewm(span=int(params['fast']), adjust=False).mean()
        slow = close.ewm(span=int(params['slow']), adjust=False).mean()
        slope = slow.pct_change(int(params['slope']))
        signal[(fast > slow) & (slope > 0.0)] = 1.0
        signal[(fast < slow) & (slope < 0.0)] = -1.0
    elif spec.family == 'trend_pullback':
        slow = close.ewm(span=int(params['slow']), adjust=False).mean()
        trend = np.sign(close - slow)
        window = int(params['z_window'])
        short_move = close.pct_change()
        mean = short_move.shift(1).rolling(window, min_periods=window).mean()
        std = short_move.shift(1).rolling(window, min_periods=window).std().replace(0.0, np.nan)
        zscore = (short_move - mean).div(std)
        event = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        event[(trend > 0.0) & (zscore < -float(params['entry']))] = 1.0
        event[(trend < 0.0) & (zscore > float(params['entry']))] = -1.0
        signal = bars15__hold_matrix(event, int(params['hold']))
    elif spec.family == 'relative_strength':
        momentum = close.pct_change(int(params['lookback']))
        valid = momentum.notna().all(axis=1)
        best = momentum.fillna(-np.inf).idxmax(axis=1)
        worst = momentum.fillna(np.inf).idxmin(axis=1)
        for symbol in universe3__SYMBOLS:
            signal.loc[valid & best.eq(symbol), symbol] = 0.5
            signal.loc[valid & worst.eq(symbol), symbol] = -0.5
    else:
        raise KeyError(spec.family)
    signal = signal.where(age.ge(spec.warmup_bars), 0.0).fillna(0.0).clip(-1.0, 1.0)
    return signal


def bars15__scope_targets(signal, scope, leverage=1.0):
    selected = pd.DataFrame(0.0, index=signal.index, columns=universe3__SYMBOLS)
    if scope == 'basket':
        selected = signal.copy()
        gross = selected.abs().sum(axis=1)
        selected = selected.div(gross.where(gross > 1.0, 1.0), axis=0).fillna(0.0)
    else:
        symbol = f'{scope}USDT' if not scope.endswith('USDT') else scope
        selected[symbol] = signal[symbol]
    selected *= float(leverage)
    targets = universe3__empty_targets(signal.index)
    for symbol in universe3__SYMBOLS:
        targets[f'futures:{symbol}'] = selected[symbol]
    return targets


def independent__build_extension_signal(spec, features, spot_close, funding, funding_z, age):
    params = spec.params
    close = features['close']
    high = features['high']
    low = features['low']
    open_ = features['open']
    volume = features['volume']
    signal = pd.DataFrame(0.0, index=close.index, columns=universe3__SYMBOLS)
    if spec.family == 'btc_beta_residual_reversion':
        alt = f"{params['alt']}USDT"
        lookback = int(params['lookback'])
        beta_window = int(params['beta_window'])
        returns = close.pct_change()
        btc_lag = returns['BTCUSDT'].shift(1)
        alt_lag = returns[alt].shift(1)
        beta = alt_lag.rolling(beta_window, min_periods=beta_window // 2).cov(btc_lag)
        beta = beta.div(btc_lag.rolling(beta_window, min_periods=beta_window // 2).var().replace(0.0, np.nan)).clip(0.1, 3.0)
        residual = close[alt].pct_change(lookback) - beta * close['BTCUSDT'].pct_change(lookback)
        z_window = int(params['z_window'])
        mean = residual.shift(1).rolling(z_window, min_periods=z_window).mean()
        std = residual.shift(1).rolling(z_window, min_periods=z_window).std().replace(0.0, np.nan)
        zscore = residual.sub(mean).div(std)
        entry = float(params['entry'])
        event = pd.Series(0.0, index=close.index)
        event[zscore > entry] = -1.0
        event[zscore < -entry] = 1.0
        signal[alt] = states__hold_signal(event, int(params['hold']))
    elif spec.family == 'efficiency_ratio_trend':
        lookback = int(params['lookback'])
        net = close.pct_change(lookback)
        travelled = close.pct_change().abs().rolling(lookback, min_periods=lookback).sum()
        efficiency = net.abs().div(travelled.replace(0.0, np.nan))
        signal = np.sign(net).where(efficiency >= float(params['min_er']), 0.0)
    elif spec.family == 'candle_volume_pressure':
        window = int(params['window'])
        signed = np.sign(close - open_) * volume
        pressure = signed.rolling(window, min_periods=window).sum().div(volume.rolling(window, min_periods=window).sum().replace(0.0, np.nan))
        event = np.sign(pressure).where(pressure.abs() >= float(params['threshold']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'volatility_expansion_direction':
        window = int(params['window'])
        recent_range = high.rolling(window, min_periods=window).max().div(low.rolling(window, min_periods=window).min().replace(0.0, np.nan)).sub(1.0)
        threshold = recent_range.shift(1).rolling(672, min_periods=336).quantile(float(params['q']))
        direction = np.sign(close.pct_change(int(params['direction'])))
        event = direction.where(recent_range > threshold, 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    else:
        raise KeyError(spec.family)
    return signal.where(age.ge(spec.warmup_bars), 0.0).fillna(0.0).clip(-1.0, 1.0)


assets5__SYMBOLS = ('BNBUSDT', 'XRPUSDT', 'DOGEUSDT')


def assets5__pair_event(score, spread, reversal):
    values = score.to_numpy(dtype=float)
    output = np.zeros_like(values)
    for row_number, row in enumerate(values):
        finite = np.isfinite(row)
        if finite.sum() < 2:
            continue
        valid_indices = np.flatnonzero(finite)
        local = row[finite]
        high = valid_indices[int(np.argmax(local))]
        low = valid_indices[int(np.argmin(local))]
        if high == low or row[high] - row[low] < spread:
            continue
        output[row_number, high] = 1.0
        output[row_number, low] = -1.0
    if reversal:
        output = -output
    return pd.DataFrame(output, index=score.index, columns=score.columns)


def assets5__rolling_pressure(micro, window):
    buy = micro['taker_buy_quote_volume'].rolling(window, min_periods=window).sum()
    total = micro['quote_volume'].rolling(window, min_periods=window).sum()
    return 2.0 * buy.div(total.replace(0.0, np.nan)) - 1.0


def assets5__build_signal(spec, features, micro, age):
    params = spec.params
    close = features['close']
    signal = pd.DataFrame(0.0, index=close.index, columns=assets5__SYMBOLS)
    if spec.family == 'flow_pressure_5m':
        pressure = assets5__rolling_pressure(micro, int(params['window']))
        event = np.sign(pressure).where(pressure.abs() >= float(params['threshold']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'metrics_taker_5m':
        ratio = np.log(micro['sum_taker_long_short_vol_ratio'].clip(lower=1e-09))
        smooth = ratio.rolling(int(params['smooth']), min_periods=int(params['smooth'])).mean()
        zscore = flow15__historical_zscore(smooth, 2016, 1008)
        event = np.sign(zscore).where(zscore.abs() >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'oi_price_5m':
        lookback = int(params['lookback'])
        oi_change = micro['sum_open_interest_value'].pct_change(lookback)
        oi_z = flow15__historical_zscore(oi_change, 2016, 1008)
        direction = np.sign(close.pct_change(lookback))
        if params['mode'] == 'expansion_continuation':
            event = direction.where(oi_z >= float(params['z']), 0.0)
        else:
            event = -direction.where(oi_z <= -float(params['z']), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_absorption_5m':
        window = int(params['window'])
        pressure = assets5__rolling_pressure(micro, window)
        net = close.pct_change(window)
        travelled = close.pct_change().abs().rolling(window, min_periods=window).sum()
        efficiency = net.abs().div(travelled.replace(0.0, np.nan))
        event = -np.sign(pressure).where((pressure.abs() >= float(params['pressure'])) & (efficiency <= float(params['efficiency'])), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_oi_agreement_5m':
        window = int(params['window'])
        pressure = assets5__rolling_pressure(micro, window)
        direction = np.sign(pressure)
        price_direction = np.sign(close.pct_change(window))
        oi_change = micro['sum_open_interest_value'].pct_change(window)
        oi_z = flow15__historical_zscore(oi_change, 2016, 1008)
        event = direction.where((pressure.abs() >= float(params['pressure'])) & direction.eq(price_direction) & (oi_z >= float(params['oi_z'])), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'average_trade_shock_5m':
        zscore = flow15__historical_zscore(np.log1p(micro['average_trade_quote']), int(params['z_window']))
        direction = np.sign(assets5__rolling_pressure(micro, 3))
        event = direction.where(zscore >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    else:
        if spec.family == 'cross_oi_price_5m':
            window = int(params['window'])
            price_z = flow15__historical_zscore(close.pct_change(window), 2016, 1008)
            oi_z = flow15__historical_zscore(micro['sum_open_interest_value'].pct_change(window), 2016, 1008)
            score = price_z.where(oi_z >= float(params['oi_z']), 0.0)
            event = assets5__pair_event(score, 0.5, params['mode'] == 'reversal')
            signal = bars15__hold_matrix(event, int(params['hold']))
        elif spec.family == 'cross_flow_5m':
            pressure = assets5__rolling_pressure(micro, int(params['window']))
            event = assets5__pair_event(pressure, float(params['spread']), params['mode'] == 'reversal')
            signal = bars15__hold_matrix(event, int(params['hold']))
        else:
            raise KeyError(spec.family)
    return signal.where(age.ge(spec.warmup_bars), 0.0).fillna(0.0).clip(-1.0, 1.0)


def assets5__scope_targets(signal, scope):
    selected = pd.DataFrame(0.0, index=signal.index, columns=assets5__SYMBOLS)
    if scope == 'basket':
        selected = signal.reindex(columns=assets5__SYMBOLS).fillna(0.0)
        gross = selected.abs().sum(axis=1)
        selected = selected.div(gross.where(gross > 1.0, 1.0), axis=0).fillna(0.0)
    else:
        symbol = f'{scope}USDT'
        selected[symbol] = signal[symbol]
    return selected.rename(columns={symbol: f'futures:{symbol}' for symbol in assets5__SYMBOLS})


def bars5__rolling_pressure(micro, window):
    buy = micro['taker_buy_quote_volume'].rolling(window, min_periods=window).sum()
    total = micro['quote_volume'].rolling(window, min_periods=window).sum()
    return 2.0 * buy.div(total.replace(0.0, np.nan)) - 1.0


def bars5__build_signal(spec, features, micro, age):
    params = spec.params
    close = features['close']
    signal = pd.DataFrame(0.0, index=close.index, columns=universe3__SYMBOLS)
    if spec.family == 'flow_pressure_5m':
        pressure = bars5__rolling_pressure(micro, int(params['window']))
        event = np.sign(pressure).where(pressure.abs() >= float(params['threshold']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'metrics_taker_5m':
        ratio = np.log(micro['sum_taker_long_short_vol_ratio'].clip(lower=1e-09))
        smooth = ratio.rolling(int(params['smooth']), min_periods=int(params['smooth'])).mean()
        zscore = flow15__historical_zscore(smooth, 2016, 1008)
        event = np.sign(zscore).where(zscore.abs() >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'oi_price_5m':
        lookback = int(params['lookback'])
        oi_change = micro['sum_open_interest_value'].pct_change(lookback)
        oi_z = flow15__historical_zscore(oi_change, 2016, 1008)
        direction = np.sign(close.pct_change(lookback))
        if params['mode'] == 'expansion_continuation':
            event = direction.where(oi_z >= float(params['z']), 0.0)
        else:
            event = -direction.where(oi_z <= -float(params['z']), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_absorption_5m':
        window = int(params['window'])
        pressure = bars5__rolling_pressure(micro, window)
        net = close.pct_change(window)
        travelled = close.pct_change().abs().rolling(window, min_periods=window).sum()
        efficiency = net.abs().div(travelled.replace(0.0, np.nan))
        event = -np.sign(pressure).where((pressure.abs() >= float(params['pressure'])) & (efficiency <= float(params['efficiency'])), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'flow_oi_agreement_5m':
        window = int(params['window'])
        pressure = bars5__rolling_pressure(micro, window)
        direction = np.sign(pressure)
        price_direction = np.sign(close.pct_change(window))
        oi_change = micro['sum_open_interest_value'].pct_change(window)
        oi_z = flow15__historical_zscore(oi_change, 2016, 1008)
        event = direction.where((pressure.abs() >= float(params['pressure'])) & direction.eq(price_direction) & (oi_z >= float(params['oi_z'])), 0.0)
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    elif spec.family == 'average_trade_shock_5m':
        zscore = flow15__historical_zscore(np.log1p(micro['average_trade_quote']), int(params['z_window']))
        direction = np.sign(bars5__rolling_pressure(micro, 3))
        event = direction.where(zscore >= float(params['z']), 0.0)
        if params['mode'] == 'reversal':
            event = -event
        signal = bars15__hold_matrix(event.fillna(0.0), int(params['hold']))
    else:
        raise KeyError(spec.family)
    return signal.where(age.ge(spec.warmup_bars), 0.0).fillna(0.0).clip(-1.0, 1.0)


minute__STEPS = {'BTC': 0.001, 'ETH': 0.001, 'SOL': 0.01}


def minute__regimes(f):
    r = f.close.shift(1).pct_change(60, fill_method=None)
    return np.where(r > 0.002, 'up', np.where(r < -0.002, 'down', np.where(r.notna(), 'flat', 'warmup')))


def fixed_contract__replay(f, signals, spec, gross, cost_bps, mode='fixed_usd', lag=1, details=False):
    if gross < 1 or mode not in ('fixed_usd', 'scaled_usd'):
        raise ValueError('invalid execution configuration')
    slip = cost_bps / 10000.0
    scale = gross if mode == 'scaled_usd' else 1
    take, stop = (spec.take_usd * scale, spec.stop_usd * scale)
    o, c, hi, lo, rate, mark = (f[k].to_numpy(float) for k in ('open', 'close', 'high', 'low', 'funding', 'funding_price'))
    assert np.isfinite(np.column_stack([o, c, hi, lo, rate, mark])).all()
    valid, regime = (f.valid.to_numpy(bool), minute__regimes(f))
    delayed = np.zeros(len(f), dtype=np.int8)
    delayed[1 + lag:] = signals[:-(1 + lag)]
    cash, q, entry, entry_cash, start = (1000.0, 0.0, 0.0, 1000.0, 0)
    pending = -1
    peak, minimum, dd = (1000.0, 1000.0, 0.0)
    eq = np.full(len(f), 1000.0)
    trades = []
    liquidated = False
    funding_paid = 0.0

    def close(i, price, reason):
        nonlocal q, cash, pending
        cash += q * (price - entry)
        trades.append({'entry_i': start, 'exit_i': i, 'entry_time': f.index[start], 'exit_time': f.index[i], 'pnl': cash - entry_cash, 'side': int(np.sign(q)), 'minutes': i - start, 'regime': regime[start], 'reason': reason})
        q, pending = (0.0, -1)
    for i in range(len(f)):
        payment = q * mark[i] * rate[i]
        cash -= payment
        funding_paid += payment
        closed = False
        if q:
            open_equity = cash + q * (o[i] - entry) - abs(q) * o[i] * slip
            minimum = min(minimum, open_equity)
            dd = max(dd, 1 - open_equity / peak)
            if open_equity <= abs(q) * o[i] * 0.0045:
                liquidation_fill = o[i] * (1 - np.sign(q) * slip)
                close(i, liquidation_fill, 'margin_open_proxy')
                liquidated = True
                eq[i:] = max(0.0, cash)
                break
        if q and (pending >= 0 and i >= pending + lag or i == len(f) - 1 or (not valid[i])):
            close(i, o[i] * (1 - np.sign(q) * slip), 'scheduled_or_terminal')
            closed = True
        if not q and (not closed) and delayed[i] and valid[i] and (i < len(f) - 2):
            side = int(delayed[i])
            entry = o[i] * (1 + side * slip)
            q = side * np.floor(max(cash, 0) * gross / entry / minute__STEPS[spec.asset]) * minute__STEPS[spec.asset]
            start, entry_cash = (i, cash)
        if q:
            adverse = lo[i] if q > 0 else hi[i]
            adverse_equity = cash + q * (adverse - entry) - abs(q) * adverse * slip
            minimum = min(minimum, adverse_equity)
            dd = max(dd, 1 - adverse_equity / peak)
            if adverse_equity <= abs(q) * adverse * 0.0045:
                close(i, adverse * (1 - np.sign(q) * slip), 'margin_intraminute_proxy')
                liquidated = True
                eq[i:] = max(0.0, cash)
                break
        value = cash + q * (c[i] - entry) - abs(q) * c[i] * slip
        eq[i] = value
        peak = max(peak, value)
        minimum = min(minimum, value)
        dd = max(dd, 1 - value / peak)
        if q and pending < 0:
            net = value - entry_cash
            if net >= take or net <= -stop or i - start + 1 >= spec.hold:
                pending = i + 1
    assert q == 0
    t = pd.DataFrame(trades)
    pnl = t.pnl if len(t) else pd.Series(dtype=float)
    assert abs(pnl.sum() - (cash - 1000)) < 1e-06
    daily = pd.Series(eq, index=f.index).resample('1D').last().diff()
    daily.iloc[0] = eq[np.flatnonzero(f.index.normalize() == f.index[0].normalize())[-1]] - 1000
    res = {'id': spec.id, 'gross': gross, 'mode': mode, 'cost_bps': cost_bps, 'lag_minutes': lag, 'take_usd': take, 'stop_usd': stop, 'terminal': max(0.0, cash), 'raw_terminal': cash, 'profit': max(0.0, cash) - 1000, 'minimum': minimum, 'dd_pct': dd * 100, 'liquidation_proxy': liquidated, 'danger_below500': minimum < 500, 'trades': len(t), 'trades_day': len(t) / (len(f) / 1440), 'mean_trade': float(pnl.mean()) if len(t) else 0.0, 'win_pct': float((pnl > 0).mean() * 100) if len(t) else 0.0, 'worst_trade': float(pnl.min()) if len(t) else 0.0, 'best_trade': float(pnl.max()) if len(t) else 0.0, 'funding_paid': funding_paid, 'positive_days': int((daily > 0).sum()), 'days': len(daily), 'worst_day': float(daily.min()), 'best_day': float(daily.max()), 'profit_without_best_day': max(0.0, cash) - 1000 - float(daily.max())}
    for rg in ('up', 'down', 'flat'):
        x = t.loc[t.regime.eq(rg), 'pnl'] if len(t) else pd.Series(dtype=float)
        res[rg + '_pnl'] = float(x.sum())
        res[rg + '_n'] = len(x)
    return (res, t if details else None, pd.Series(eq, index=f.index) if details else None)


def pairs__features(frames, a, b, n):
    x, y = (frames[a], frames[b])
    assert x.index.equals(y.index)
    ra = x.close.pct_change(fill_method=None)
    rb = y.close.pct_change(fill_method=None)
    covariance = ra.rolling(1440, min_periods=720).cov(rb).shift(1)
    beta = (covariance / rb.rolling(1440, min_periods=720).var().shift(1)).clip(0.25, 3.0)
    corr = ra.rolling(1440, min_periods=720).corr(rb).shift(1)
    residual = ra - beta * rb
    sigma = residual.rolling(240, min_periods=120).std().shift(1) * np.sqrt(n)
    gap = x.close.pct_change(n, fill_method=None) - beta * y.close.pct_change(n, fill_method=None)
    score = gap / sigma.replace(0, np.nan)
    leader = y.close.pct_change(n, fill_method=None) / (rb.rolling(240, min_periods=120).std().shift(1) * np.sqrt(n)).replace(0, np.nan)
    flow = y.signed.rolling(n).sum() / y.volume.rolling(n).sum().replace(0, np.nan)
    valid = x.valid.rolling(1440, min_periods=720).min().eq(1) & y.valid.rolling(1440, min_periods=720).min().eq(1)
    valid &= score.notna() & beta.notna() & corr.gt(0.2)
    return pd.DataFrame({'score': score, 'beta': beta, 'leader': leader, 'flow': flow, 'corr': corr, 'valid': valid}, index=x.index)


def pairs__replay(frames, s, sig, beta, cost_bps, lag=1, details=False):
    a, b = (frames[s.asset], frames[s.hedge_asset])
    assert a.index.equals(b.index) and a.index.equals(frames['BTC'].index)
    n = len(a)
    slip = cost_bps / 10000.0
    arrays = []
    for f in (a, b):
        v = [f[k].to_numpy(float) for k in ('open', 'close', 'high', 'low', 'funding', 'funding_price')]
        assert np.isfinite(np.column_stack(v)).all()
        arrays.append(v)
    (o1, c1, h1, l1, r1, m1), (o2, c2, h2, l2, r2, m2) = arrays
    valid = a.valid.to_numpy(bool) & b.valid.to_numpy(bool)
    regime = minute__regimes(frames['BTC'])
    delay = 1 + lag
    d = np.zeros(n, np.int8)
    d[delay:] = sig[:-delay]
    hedge = np.ones(n)
    hedge[delay:] = beta[:-delay] if s.hedge_mode == 'beta' else 1.0
    cash = 1000.0
    q1 = q2 = e1 = e2 = 0.0
    entry_cash = 1000.0
    start = 0
    pending = -1
    peak = minimum = 1000.0
    dd = 0.0
    liq = False
    funding = 0.0
    max_gross = 0.0
    skipped = 0
    eq = np.full(n, 1000.0)
    trades = []
    entry_beta = 1.0

    def close(i, p1, p2, reason):
        nonlocal cash, q1, q2, pending
        cash += q1 * (p1 - e1) + q2 * (p2 - e2)
        trades.append({'entry_time': a.index[start], 'exit_time': a.index[i], 'pnl': cash - entry_cash, 'side': int(np.sign(q1)), 'q_asset': q1, 'q_hedge': q2, 'entry_beta': entry_beta, 'entry_gross': (abs(q1) * e1 + abs(q2) * e2) / entry_cash, 'minutes': i - start, 'btc_regime': regime[start], 'reason': reason})
        q1 = q2 = 0.0
        pending = -1
    for i in range(n):
        paid = q1 * m1[i] * r1[i] + q2 * m2[i] * r2[i]
        cash -= paid
        funding += paid
        closed = False
        if q1:
            gross = abs(q1) * o1[i] + abs(q2) * o2[i]
            value = cash + q1 * (o1[i] - e1) + q2 * (o2[i] - e2) - gross * slip
            minimum = min(minimum, value)
            dd = max(dd, 1 - value / peak)
            if value <= gross * 0.0045:
                close(i, o1[i] * (1 - np.sign(q1) * slip), o2[i] * (1 - np.sign(q2) * slip), 'margin_open_proxy')
                liq = True
                eq[i:] = max(0.0, cash)
                break
        if q1 and (pending >= 0 and i >= pending + lag or i == n - 1 or (not valid[i])):
            close(i, o1[i] * (1 - np.sign(q1) * slip), o2[i] * (1 - np.sign(q2) * slip), 'scheduled_or_terminal')
            closed = True
        if not q1 and (not closed) and d[i] and valid[i] and (i < n - 2):
            direction = int(d[i])
            ratio = float(hedge[i])
            e1 = o1[i] * (1 + direction * slip)
            e2 = o2[i] * (1 - direction * slip)
            assert 0.25 <= ratio <= 3.0
            w1 = 1 / (1 + ratio)
            w2 = ratio / (1 + ratio)
            amount1 = np.floor(max(cash, 0) * w1 / e1 / minute__STEPS[s.asset]) * minute__STEPS[s.asset]
            amount2 = np.floor(max(cash, 0) * w2 / e2 / minute__STEPS[s.hedge_asset]) * minute__STEPS[s.hedge_asset]
            if amount1 > 0 and amount2 > 0:
                q1 = direction * amount1
                q2 = -direction * amount2
                start = i
                entry_cash = cash
                entry_beta = ratio
                gross = (abs(q1) * e1 + abs(q2) * e2) / cash
                assert gross <= 1 + 1e-12
                max_gross = max(max_gross, gross)
            else:
                skipped += 1
        if q1:
            p1 = l1[i] if q1 > 0 else h1[i]
            p2 = l2[i] if q2 > 0 else h2[i]
            gross = abs(q1) * p1 + abs(q2) * p2
            adverse = cash + q1 * (p1 - e1) + q2 * (p2 - e2) - gross * slip
            minimum = min(minimum, adverse)
            dd = max(dd, 1 - adverse / peak)
            if adverse <= gross * 0.0045:
                close(i, p1 * (1 - np.sign(q1) * slip), p2 * (1 - np.sign(q2) * slip), 'margin_adverse_bound')
                liq = True
                eq[i:] = max(0.0, cash)
                break
        value = cash + q1 * (c1[i] - e1) + q2 * (c2[i] - e2) - (abs(q1) * c1[i] + abs(q2) * c2[i]) * slip
        eq[i] = value
        minimum = min(minimum, value)
        peak = max(peak, value)
        dd = max(dd, 1 - value / peak)
        if q1 and pending < 0 and (value - entry_cash >= s.take or value - entry_cash <= -s.stop or i - start + 1 >= s.hold):
            pending = i + 1
    assert q1 == q2 == 0
    t = pd.DataFrame(trades)
    pnl = t.pnl if len(t) else pd.Series(dtype=float)
    assert abs(pnl.sum() - (cash - 1000)) < 1e-06
    equity = pd.Series(eq, index=a.index)
    daily = equity.resample('1D').last().diff()
    daily.iloc[0] = equity.resample('1D').last().iloc[0] - 1000
    monthly = equity.resample('MS').last().diff()
    monthly.iloc[0] = equity.resample('MS').last().iloc[0] - 1000
    result = {'id': s.id, 'terminal': max(0.0, cash), 'profit': max(0.0, cash) - 1000, 'minimum': minimum, 'dd_pct': dd * 100, 'trades': len(t), 'trades_day': len(t) / (n / 1440), 'mean_trade': float(pnl.mean()) if len(t) else 0, 'win_pct': float(pnl.gt(0).mean() * 100) if len(t) else 0, 'worst_trade': float(pnl.min()) if len(t) else 0, 'funding_paid': funding, 'max_entry_gross': max_gross, 'skipped_zero_size': skipped, 'positive_days': int(daily.gt(0).sum()), 'days': len(daily), 'best_day': float(daily.max()), 'profit_without_best_day': cash - 1000 - float(daily.max()), 'best_month': float(monthly.max()), 'profit_without_best_month': cash - 1000 - float(monthly.max()), 'positive_months': int(monthly.gt(0).sum()), 'months': len(monthly), 'liquidation_proxy': liq, 'danger_below500': minimum < 500}
    for rg in ('up', 'down', 'flat'):
        p = t.loc[t.btc_regime.eq(rg), 'pnl'] if len(t) else pd.Series(dtype=float)
        result[rg + '_pnl'] = float(p.sum())
        result[rg + '_n'] = len(p)
    return (result, t if details else None, equity if details else None)


def pairs__signals(f, s):
    if s.family == 'residual_fade':
        v = -np.sign(f.score).where(f.score.abs() > s.threshold, 0)
    elif s.family == 'relative_momentum':
        v = np.sign(f.score).where(f.score.abs() > s.threshold, 0)
    elif s.family == 'leader_catchup':
        v = np.sign(f.leader).where((f.leader.abs() > 1) & (f.leader * f.score < 0) & (f.score.abs() > 0.75), 0)
    elif s.family == 'flow_catchup':
        v = np.sign(f.flow).where((f.flow.abs() > 0.25) & (f.flow * f.score < 0) & (f.score.abs() > 0.75), 0)
    else:
        raise ValueError(s.family)
    return (v.where(f.valid, 0).fillna(0).to_numpy(np.int8), f.beta.fillna(1).to_numpy())


minute__ASSETS = ('BTC', 'ETH', 'SOL')


def filtered__signal(frames, s):
    f = frames[s.asset]
    n = s.lookback
    flow = f.signed.rolling(n).sum() / f.volume.rolling(n).sum().replace(0, np.nan)
    ret = f.close.pct_change(n, fill_method=None)
    base = np.sign(flow).where((flow.abs() > s.threshold) & (flow * ret <= 0), 0).fillna(0)
    one = f.close.pct_change(fill_method=None)
    trend = f.close.pct_change(60, fill_method=None)
    vol = one.rolling(60, min_periods=60).std()
    mask = f.valid.rolling(60).min().eq(1)
    if s.filter == 'trend_opposed':
        mask &= base * trend <= 0
    elif s.filter == 'trend_aligned':
        mask &= base * trend >= 0
    elif s.filter == 'balanced_market':
        mask &= trend.abs().le(0.005) & vol.le(vol.rolling(1440, min_periods=120).median().shift(1) * 1.5)
    elif s.filter == 'persistent_flow':
        signs = np.sign(f.signed)
        score = signs.rolling(3).sum()
        mask &= base * score >= 1
    elif s.filter == 'price_reclaim':
        mask &= base * one > 0
    elif s.filter == 'deceleration':
        mask &= one.abs() < one.abs().rolling(10).mean().shift(1)
    elif s.filter == 'volume_exhaustion':
        mask &= (f.volume.rolling(n).mean() > f.volume.rolling(60).mean().shift(1)) & (f.volume < f.volume.shift(1))
    elif s.filter == 'adaptive_side':
        past_side = base.shift(7)
        matured = past_side * (f.close / f.open.shift(5) - 1) - 5e-05
        long = matured.where(past_side.eq(1)).rolling(2880, min_periods=30).mean().shift(1)
        short = matured.where(past_side.eq(-1)).rolling(2880, min_periods=30).mean().shift(1)
        mask &= base.eq(1) & long.gt(0) | base.eq(-1) & short.gt(0)
    elif s.filter == 'peer_reclaim':
        peers = [a for a in minute__ASSETS if a != s.asset]
        peer_ret = pd.concat([frames[a].close.pct_change(n, fill_method=None) for a in peers], axis=1).mean(axis=1)
        peer_valid = pd.concat([frames[a].valid.rolling(n).min().eq(1) for a in peers], axis=1).all(axis=1)
        mask &= peer_valid & (base * peer_ret > 0) & (base * (ret - peer_ret) < 0)
    elif s.filter != 'baseline':
        raise ValueError(s.filter)
    return base.where(mask, 0).fillna(0).to_numpy(np.int8)


minute__SLIP_BPS = {'BTC': 0.5, 'ETH': 1.0, 'SOL': 2.0}


minute__VARIANTS = {'ideal': (0.0, 1), 'proxy': (1.0, 1), 'slip2': (2.0, 1), 'delay1m': (1.0, 2)}


def minute__replay(f, signals, s, variant='proxy', details=False):
    costmult, lag = minute__VARIANTS[variant]
    slip = minute__SLIP_BPS[s.asset] * costmult / 10000.0
    o, c, hi, lo = (f[k].to_numpy(float) for k in ('open', 'close', 'high', 'low'))
    rates, mark = (f.funding.to_numpy(float), f.funding_price.to_numpy(float))
    valid = f.valid.to_numpy(bool)
    rg = minute__regimes(f)
    delayed = np.zeros(len(f), dtype=np.int8)
    if 1 + lag < len(f):
        delayed[1 + lag:] = signals[:-(1 + lag)]
    cash, q, entry_px, entry_cash, entry_i = (1000.0, 0.0, 0.0, 1000.0, 0)
    peak, minimum, maxdd = (1000.0, 1000.0, 0.0)
    pending = False
    pending_since = 0
    trades, eq = ([], np.full(len(f), 1000.0))
    liquidation = False
    for i in range(len(f)):
        if not np.isfinite(o[i]) or not np.isfinite(c[i]):
            raise ValueError('missing execution price; cannot skip open risk')
        cash -= q * mark[i] * rates[i]
        just_closed = False
        if q and (pending and i >= pending_since + lag or i == len(f) - 1 or (not valid[i])):
            fill = o[i] * (1 - np.sign(q) * slip)
            cash += q * (fill - entry_px)
            trades.append({'entry_i': entry_i, 'exit_i': i, 'side': int(np.sign(q)), 'pnl': cash - entry_cash, 'minutes': i - entry_i, 'entry_time': f.index[entry_i], 'exit_time': f.index[i], 'regime': rg[entry_i]})
            q, pending, just_closed = (0.0, False, True)
        if not q and (not just_closed) and delayed[i] and valid[i] and (i < len(f) - 2):
            side = int(delayed[i])
            entry_px = o[i] * (1 + side * slip)
            q = side * np.floor(max(cash, 0) / entry_px / minute__STEPS[s.asset]) * minute__STEPS[s.asset]
            entry_i, entry_cash = (i, cash)
        if q:
            adverse = lo[i] if q > 0 else hi[i]
            low_equity = cash + q * (adverse - entry_px) - abs(q) * adverse * slip
            minimum = min(minimum, low_equity)
            maxdd = max(maxdd, 1 - low_equity / peak)
            if low_equity <= abs(q) * adverse * 0.0045:
                liquidation = True
                cash = max(0.0, low_equity)
                trades.append({'entry_i': entry_i, 'exit_i': i, 'side': int(np.sign(q)), 'pnl': cash - entry_cash, 'minutes': i - entry_i, 'entry_time': f.index[entry_i], 'exit_time': f.index[i], 'regime': rg[entry_i]})
                q = 0.0
                eq[i:] = cash
                break
        liquidation_value = cash + q * (c[i] - entry_px) - abs(q) * c[i] * slip
        eq[i] = liquidation_value
        peak = max(peak, liquidation_value)
        minimum = min(minimum, liquidation_value)
        maxdd = max(maxdd, 1 - liquidation_value / peak)
        if q and (not pending):
            net = liquidation_value - entry_cash
            if net >= s.take_usd or net <= -s.stop_usd or i - entry_i + 1 >= s.hold:
                pending, pending_since = (True, i + 1)
    assert q == 0, 'open terminal position'
    t = pd.DataFrame(trades)
    daily_eq = pd.Series(eq, index=f.index).resample('1D').last()
    daily = daily_eq.diff()
    daily.iloc[0] = daily_eq.iloc[0] - 1000
    n = len(t)
    pnl = t.pnl if n else pd.Series(dtype=float)
    res = {'id': s.id, 'asset': s.asset, 'family': s.family, 'variant': variant, 'terminal': cash, 'profit': cash - 1000, 'minimum': minimum, 'max_dd_pct': maxdd * 100, 'trades': n, 'trades_day': n / (len(f) / 1440), 'win_pct': pnl.gt(0).mean() * 100 if n else 0, 'mean_trade': pnl.mean() if n else 0, 'median_trade': pnl.median() if n else 0, 'best_trade': pnl.max() if n else 0, 'worst_trade': pnl.min() if n else 0, 'mean_hold_min': t.minutes.mean() if n else 0, 'positive_days': int(daily.gt(0).sum()), 'days': len(daily), 'worst_day': daily.min(), 'best_day': daily.max(), 'profit_without_best_day': cash - 1000 - daily.max(), 'liquidation': liquidation, 'danger': minimum < 500, 'long_trades': int(t.side.gt(0).sum()) if n else 0, 'short_trades': int(t.side.lt(0).sum()) if n else 0}
    for regime in ('up', 'down', 'flat'):
        part = t.loc[t.regime.eq(regime), 'pnl'] if n else pd.Series(dtype=float)
        res[f'{regime}_n'] = len(part)
        res[f'{regime}_pnl'] = float(part.sum())
    assert abs(pnl.sum() - (cash - 1000)) < 1e-06, 'trade/equity accounting mismatch'
    return (res, t if details else None, pd.DataFrame({'equity': eq}, index=f.index) if details else None)


def minute__signal(f, s):
    n = s.lookback
    flow = f.signed.rolling(n).sum() / f.volume.rolling(n).sum().replace(0, np.nan)
    ret = f.close.pct_change(n, fill_method=None)
    vol = f.close.pct_change(fill_method=None).rolling(60, min_periods=30).std() * np.sqrt(n)
    z = ret / vol.replace(0, np.nan)
    mask = f.valid.rolling(max(n, 30)).min().eq(1)
    if s.family == 'flow':
        score = flow.where(flow.abs() > s.threshold, 0.0)
    elif s.family == 'displacement':
        score = z.where(z.abs() > 0.5 + s.threshold * 3, 0.0)
    elif s.family == 'absorption':
        score = flow.where((flow.abs() > s.threshold) & (flow * ret <= 0), 0.0)
    elif s.family == 'liquidation':
        total = f.liquidations.rolling(n).sum()
        score = (f.liq_signed.rolling(n).sum() / total.replace(0, np.nan)).where((total > f.liquidations.rolling(120, min_periods=30).mean().shift(1) * n * 2) & (total > 0), 0.0)
        mask &= f.liq_valid.rolling(n).min().eq(1)
    elif s.family == 'volume_impulse':
        relvol = f.volume.rolling(n).mean() / f.volume.rolling(60, min_periods=30).mean().shift(1)
        score = ret.where((relvol > 1.0 + 3 * s.threshold) & (z.abs() > 1), 0.0)
    else:
        raise ValueError(s.family)
    return (np.sign(score).where(mask, 0).fillna(0) * s.direction).to_numpy(dtype=np.int8)


def seconds__signal(f, s):
    n = s.lookback
    flow = f.capture_signed.rolling(n).sum() / f.capture_volume.rolling(n).sum().replace(0, np.nan)
    ret = f.signal_price.pct_change(n, fill_method=None)
    active = f.capture_count.rolling(n).sum().ge(20) & f.signal_price.notna()
    base = np.sign(flow).where(flow.abs().gt(0.3), 0)
    if s.family == 'absorption':
        base = base.where(flow * ret <= 0, 0)
    elif s.family == 'exhaustion':
        base = -base.where((flow * ret > 0) & (f.capture_volume < f.capture_volume.shift(1)) & (f.capture_volume.rolling(n).mean() > f.capture_volume.rolling(720, min_periods=120).mean().shift(1)), 0)
    elif s.family == 'reversal':
        vol = ret.rolling(720, min_periods=120).std().shift(1)
        base = -np.sign(ret).where((ret.abs() > 1.5 * vol) & flow.abs().lt(0.6), 0)
    elif s.family != 'flow':
        raise ValueError(s.family)
    return base.where(active, 0).fillna(0).to_numpy(np.int8)
