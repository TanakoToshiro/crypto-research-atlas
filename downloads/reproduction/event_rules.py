"""Explicit event-study rules. These functions do not simulate a trading account.

Inputs must be reconstructed from timestamp/sequence-verified quotes and trades.
Future quotes are labels only. Full-window quality exclusions are retrospective.
"""
import numpy as np
import pandas as pd


def best_quote_events(q, valid_minutes, day, horizons=(5,15,30)):
    """Quote-event frame: clock (UTC ns), bid, ask, bq, aq; 1,440 book masks.

    Both rules use the SAME abs(OFI)>=1 sample. Static imbalance is a control,
    not an independent unrestricted imbalance strategy. Quotes strictly precede
    decision/entry/exit timestamps. Maximum permitted age is two seconds.
    """
    second=1_000_000_000
    hour=3600*second
    previous=q.shift()
    valid=q[['bid','ask','bq','aq']].gt(0).all(axis=1)&q.bid.lt(q.ask)
    flow=(q.bq.where(q.bid.ge(previous.bid),0)-previous.bq.where(q.bid.le(previous.bid),0)
          -q.aq.where(q.ask.le(previous.ask),0)+previous.aq.where(q.ask.ge(previous.ask),0))
    flow=flow.where(valid&valid.shift(fill_value=False),0.)
    time=q.clock.to_numpy()
    start=pd.Timestamp(day,tz='UTC').value
    decisions=np.arange(start+30*second,start+24*hour-31*second,5*second,dtype=np.int64)
    decision_idx=np.searchsorted(time,decisions,side='left')-1
    left=np.searchsorted(time,decisions-5*second,side='left')-1
    entry=decisions+second
    entry_idx=np.searchsorted(time,entry,side='left')-1
    cumul=np.r_[0.,np.cumsum(flow.to_numpy())]
    impulse=cumul[decision_idx+1]-cumul[left+1]
    size=(q.bq.to_numpy()[decision_idx]+q.aq.to_numpy()[decision_idx])/2
    ofi=np.divide(impulse,size,out=np.zeros_like(impulse),where=size>0)
    total_size=q.bq.to_numpy()+q.aq.to_numpy()
    imbalance=np.divide(q.bq.to_numpy()-q.aq.to_numpy(),total_size,out=np.zeros(len(q)),where=total_size>0)
    safe=np.asarray(valid_minutes,dtype=bool)
    if safe.shape!=(1440,):raise ValueError('Exactly 1440 quality masks required')
    first_min=((decisions-5*second-start)//(60*second)).astype(int)
    last_min=((entry+30*second-start)//(60*second)).astype(int)
    prefix=np.r_[0,np.cumsum(~safe)]
    ok=(prefix[last_min+1]-prefix[first_min])==0
    for stamps,idx in ((decisions,decision_idx),(entry,entry_idx)):
        ok &= (idx>=0)&valid.to_numpy()[idx]&(stamps-time[idx]>0)&(stamps-time[idx]<=2*second)
    rows=[]
    for horizon in horizons:
        if horizon not in (5,15,30):raise ValueError('Published horizons are 5, 15, 30 seconds')
        close=np.searchsorted(time,entry+horizon*second,side='left')-1
        good=ok&valid.to_numpy()[close]&(entry+horizon*second-time[close]<=2*second)
        initial_mid=q.bid.to_numpy()[entry_idx]+q.ask.to_numpy()[entry_idx]
        ratio_mid=np.divide(q.bid.to_numpy()[close]+q.ask.to_numpy()[close],initial_mid,
                            out=np.ones(len(entry_idx)),where=initial_mid>0)
        raw_mid=1e4*(ratio_mid-1)
        for rule,value,mask in (('ofi',ofi,np.abs(ofi)>=1),('imbalance',imbalance[decision_idx],np.abs(ofi)>=1)):
            ix=np.flatnonzero(good&mask&(value!=0))
            side=np.sign(value[ix])
            buy=np.where(side>0,q.ask.to_numpy()[entry_idx[ix]],q.bid.to_numpy()[entry_idx[ix]])
            sell=np.where(side>0,q.bid.to_numpy()[close[ix]],q.ask.to_numpy()[close[ix]])
            ratio=sell/buy
            rows.append(pd.DataFrame(dict(day=str(day),decision=decisions[ix],horizon=horizon,rule=rule,
                                         side=side,ofi=ofi[ix],mid_bps=side*raw_mid[ix],
                                         net_bps=1e4*(side*(ratio-1)-.0005*(1+ratio)))))
    return pd.concat(rows,ignore_index=True)


def recovery_membership(events, family):
    """Select an already replayed shock-event table, without generating fills.

    A qualifying shock is a one-second signed quote-notional imbalance with
    abs(flow)>=0.8*max(total,1), and abs(flow) above the 99.5th percentile of
    dominant seconds in the first seven days of that month. Candidate cooldown
    is 360s. Decision is after 5/15/30s; trade is at decision+1s.
    """
    depleted=(events.depth_loss>=.30)&(events.initial_push>=1.)
    if family=='recovery_reversal':
        return depleted&(events.recovery>=.70)&(events.extension<=.5)
    if family=='weak_depth_continuation':
        return depleted&(events.recovery<=.30)&(events.follow_ratio>=.25)&events.followthrough
    raise ValueError(family)


def recovery_features(depth, mid, flow, trigger, side, confirm, columns):
    """Source-derived feature formulas on replayed event offsets.

    Depth is opposite-side quote notional within +/-10bp of pre-shock mid,
    with a fixed price band. columns maps offsets -1..31 etc to array indexes.
    flow is a day's signed one-second quote-notional tape.
    """
    pre=depth[0]
    initial=depth[columns[0]:columns[2]+1].min()
    loss=pre-initial
    move=side*10_000*(mid/mid[0]-1)
    index=columns[confirm]
    fraction=(depth[index]-initial)/loss if loss>0 else np.nan
    extension=move[columns[confirm-2]:index+1].max()-move[columns[confirm-3]]
    follow=side*flow[trigger:trigger+confirm-1].sum()/abs(flow[trigger-1])
    last_flow=side*flow[trigger+confirm-4:trigger+confirm-1].sum()
    return dict(depth_loss=1-initial/pre,initial_push=move[columns[0]:columns[2]+1].max(),
                recovery=fraction,extension=extension,follow_ratio=follow,
                followthrough=follow>=.25 and last_flow>0)


def crossing_quote_bps(entry_bid,entry_ask,exit_bid,exit_ask,side):
    """Commission 0.05% per side; no depth walk, queue, or account sizing."""
    ratio=(exit_bid if side>0 else exit_ask)/(entry_ask if side>0 else entry_bid)
    return 10_000*(side*(ratio-1)-.0005*(1+ratio))
