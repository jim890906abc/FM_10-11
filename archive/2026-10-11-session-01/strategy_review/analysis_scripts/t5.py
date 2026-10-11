import pandas as pd, numpy as np
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
b=pd.read_csv(P+'MNQ_tv_official_badj_15min_bars.csv',usecols=['ts_event','open','high','low','close'],dtype={'open':'float32','high':'float32','low':'float32','close':'float32'})
b['ts']=pd.to_datetime(b.ts_event,utc=True).dt.tz_convert('America/New_York')
b['d']=b.ts.dt.date.astype(str); b['m']=b.ts.dt.hour*60+b.ts.dt.minute
f=pd.read_csv(P+'mnq_calendar_quality_flags.csv',usecols=['session_date','strict_eligible'])
ok=set(f[f.strict_eligible].session_date)
r=b[(b.m>=570)&(b.m<945)&b.d.isin(ok)]
g=r.groupby('d')
o930=g.apply(lambda x:x[x.m==570].open.iloc[0] if (x.m==570).any() else np.nan)
c1100=g.apply(lambda x:x[x.m==660].close.iloc[0] if (x.m==660).any() else np.nan)  # close of 11:00 bar = 11:15
o1115=g.apply(lambda x:x[x.m==675].open.iloc[0] if (x.m==675).any() else np.nan)
c1530=g.apply(lambda x:x[x.m==930].close.iloc[0] if (x.m==930).any() else np.nan) # 15:45
lo=g.apply(lambda x:x[x.m<=660].low.min())
hi=g.apply(lambda x:x[x.m<=660].high.max())
D=pd.DataFrame({'o':o930,'c11':c1100,'e':o1115,'x':c1530,'lo':lo,'hi':hi}).dropna()
D['drift']=(D.x-D.e)/D.e*1e4  # bps
D['morn']=(D.c11-D.o)/D.o*1e4
D['pos']=(D.c11-D.lo)/(D.hi-D.lo)
print('sessions',len(D))
print('uncond 11:15->15:45 long drift bps mean %.1f, hit %.2f'%(D.drift.mean(),(D.drift>0).mean()))
for th in [0,50,100]:
    s=D[(D.morn>th)&(D.pos>0.72)]
    print(f'morning>{th}bps & close near high (pos>0.72): n={len(s)} drift mean {s.drift.mean():.1f}bps hit {(s.drift>0).mean():.2f}')
v=pd.read_csv('/home/test/Codex/factor_minier/research/results/MNQ/15m/legacy-diagnostics/c555c814e37efd67c6910306944a6d188da35ae93a85a2fc5080645792170671/base/trades.csv',usecols=['session_id','entry_price','exit_price','r'])
v['bps']=(v.exit_price-v.entry_price)/v.entry_price*1e4
print('VPL025 trades: n=%d mean gross bps %.1f hit %.2f'%(len(v),v.bps.mean(),(v.bps>0).mean()))
s=D[D.index.isin(v.session_id)]
print('VPL025 signal days 11:15->15:45 drift mean %.1f bps hit %.2f'%(s.drift.mean(),(s.drift>0).mean()))
