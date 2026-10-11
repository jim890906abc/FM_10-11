import pandas as pd, numpy as np
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
b=pd.read_csv(P+'MNQ_tv_official_badj_5min_bars.csv',usecols=['ts_event','open','high','low','close'])
b=b[b.ts_event>='2021-06-27'].reset_index(drop=True)
t=pd.to_datetime(b.ts_event,utc=True); ny=t.dt.tz_convert('America/New_York')
m=(ny.dt.hour*60+ny.dt.minute).values; s=(ny+pd.Timedelta(hours=6)).dt.date.astype(str).values
f=pd.read_csv(P+'mnq_calendar_quality_flags.csv',usecols=['session_date','strict_eligible']); ok=set(f[f.strict_eligible].session_date)
seg=pd.read_csv(P+'segment_offsets.csv'); seg['s']=pd.to_datetime(seg.active_start_timestamp_utc); seg['e']=pd.to_datetime(seg.active_end_timestamp_utc)
S=pd.read_pickle('/tmp/mnqrev/sig_WOSS.pkl')
S['off']=0.0
for _,r in seg.iterrows():
    S.loc[(S.t>=r.s)&(S.t<r.e),'off']=r.tv_official_badj_offset
o,h,l,c=b.open.values,b.high.values,b.low.values,b.close.values
def sim(i,d,stop,tr=1.5,mh=12,tf=5):
    j=i+1
    if j>=len(b) or s[j]!=s[i] or (945<=m[j]<1080) or s[i] not in ok: return None
    entry=o[j]+0.5*d; risk=(entry-stop)*d+0.5
    if risk<=0.5: return None
    tgt=entry+d*tr*risk+0.5*d; k=j
    while True:
        if k>=len(b) or s[k]!=s[j]: ex=c[k-1]-0.5*d; break
        if (d==1 and l[k]<=stop) or (d==-1 and h[k]>=stop): ex=(min(stop,o[k]) if d==1 else max(stop,o[k]))-0.5*d; break
        if (d==1 and h[k]>=tgt) or (d==-1 and l[k]<=tgt): ex=tgt-0.5*d; break
        if k-j+1>=mh or (m[k]+tf>=945 and m[k]<1080): ex=c[k]-0.5*d; break
        k+=1
    return ((ex-entry)*d)/risk-0.75/risk
S['dist']=(S.px-S.stop)*S.d
S['pass_adj']=S.dist>=0.0033*S.px
S['pass_raw']=S.dist>=0.0033*(S.px-S.off)
rs=[]
for r in S.itertuples():
    if not r.pass_raw and not r.pass_adj:
        # sample of below-floor signals to see their R (any floor)
        pass
    rr=sim(r.i,r.d,r.stop)
    rs.append(rr)
S['r']=rs
S=S.dropna(subset=['r'])
def st(x): return f"n={len(x)} meanR={x.r.mean():.3f} t={x.r.mean()/x.r.std()*np.sqrt(len(x)):.2f}"
print('all builder signals (no floor):',st(S))
print('pass adj floor:',st(S[S.pass_adj]))
print('raw-only (pass raw, fail adj):',st(S[S.pass_raw&~S.pass_adj]))
print('fail both floors (e.g. small bars):',st(S[~S.pass_raw]))
S['wd']=S.t.dt.tz_convert('America/New_York').dt.weekday
print('weekday counts of signals (NY):',S.wd.value_counts().sort_index().to_dict())
x=S[S.pass_adj]; print('pass_adj long',st(x[x.d==1]),'| short',st(x[x.d==-1]))
