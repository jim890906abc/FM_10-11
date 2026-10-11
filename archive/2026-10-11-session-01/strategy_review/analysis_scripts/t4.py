import pandas as pd, numpy as np
out=pd.read_pickle('/tmp/mnqrev/trades.pkl')
seg=pd.read_csv('/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/segment_offsets.csv')
seg['s']=pd.to_datetime(seg.active_start_date); seg['e']=pd.to_datetime(seg.active_end_date)
def off(d):
    d=pd.Timestamp(d)
    m=seg[(seg.s<=d)&(seg.e>d)]
    return float(m.tv_official_badj_offset.iloc[0]) if len(m) else np.nan
v=pd.read_csv('/home/test/Codex/factor_minier/research/results/MNQ/15m/legacy-diagnostics/c555c814e37efd67c6910306944a6d188da35ae93a85a2fc5080645792170671/base/trades.csv',usecols=['session_id','entry_price','stop_order_price','r','quantity'])
v=v.rename(columns={'session_id':'session_date','entry_price':'entry_fill','r':'net_r'})
v['risk_pts']=(v.entry_fill-v.stop_order_price).abs()
for k,t in list(out.items())+[('VPL',v)]:
    t=t.copy()
    t['off']=t.session_date.map(off)
    t['raw']=t.entry_fill-t.off
    t['ratio']=t.entry_fill/t.raw
    if 'risk_pts' not in t:
        # initial_risk_usd = q*(pts+2ticks)*2 + q*1 commission (0.5/side)
        t['risk_pts']=(t.initial_risk_usd/t.quantity-1.0)/2.0-0.5
    t['risk_pct_raw']=t.risk_pts/t.raw
    t['risk_pct_adj']=t.risk_pts/t.entry_fill
    live_pc=t.risk_pct_raw*29000*2+1+1.0  # +2 ticks slip ($1) +$1 commission
    t['live_q']=np.floor(500/live_pc).clip(upper=15)
    print(f"{k:5s} adj/raw ratio median {t.ratio.median():.3f} (2021-22 {t[t.session_date<'2023'].ratio.median():.3f}); risk%raw median {t.risk_pct_raw.median()*100:.2f}% min {t.risk_pct_raw.min()*100:.2f}%; "
          f"live@29000 zero-qty frac {(t.live_q<1).mean():.2f} (meanR of those {t[t.live_q<1].net_r.mean():.2f}, n={int((t.live_q<1).sum())}); q=1 frac {(t.live_q==1).mean():.2f}")
    # trades in backtest whose adj-pct risk barely passed floor: raw pct below 0.33%?
    print(f"      trades with risk%adj<0.40% (near floor): {(t.risk_pct_adj<0.004).mean():.2f}")
