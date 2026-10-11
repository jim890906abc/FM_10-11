import pandas as pd, numpy as np
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
b=pd.read_csv(P+'MNQ_tv_official_badj_15min_bars.csv',usecols=['ts_event','open','high','low','close'])
b=b[b.ts_event>='2021-06-27'].reset_index(drop=True)
b['t']=pd.to_datetime(b.ts_event,utc=True)
ny=b.t.dt.tz_convert('America/New_York'); b['m']=ny.dt.hour*60+ny.dt.minute
b['sess']=(ny+pd.Timedelta(hours=6)).dt.date.astype(str)
f=pd.read_csv(P+'mnq_calendar_quality_flags.csv',usecols=['session_date','strict_eligible']); ok=set(f[f.strict_eligible].session_date)
idx={t:i for i,t in enumerate(b.t)}
o,h,l,c,m,s=b.open.values,b.high.values,b.low.values,b.close.values,b.m.values,b.sess.values
TR={'VPD':2.0,'PLAS':2.0,'PARA':1.5}
def sim(i,d,tr):
    j=i+1
    if j>=len(b) or s[j]!=s[i] or (945<=m[j]<1080) or s[i] not in ok: return None
    stop=l[i] if d==1 else h[i]
    entry=o[j]+0.5*d; risk=(entry-stop)*d+0.5
    if risk<=0.5: return None
    tgt=entry+d*tr*risk+0.5*d; k=j
    while True:
        if k>=len(b) or s[k]!=s[j]: ex=c[k-1]-0.5*d; break
        if (d==1 and l[k]<=stop) or (d==-1 and h[k]>=stop): ex=(min(stop,o[k]) if d==1 else max(stop,o[k]))-0.5*d; break
        if (d==1 and h[k]>=tgt) or (d==-1 and l[k]<=tgt): ex=tgt-0.5*d; break
        if k-j+1>=12 or (m[k]+15>=945 and m[k]<1080): ex=c[k]-0.5*d; break
        k+=1
    return ((ex-entry)*d)/risk-0.75/risk
for k in TR:
    A=pd.read_pickle(f'/tmp/mnqrev/sig_{k}_adj.pkl'); Rr=pd.read_pickle(f'/tmp/mnqrev/sig_{k}_raw.pkl')
    out={}
    for name,S in [('adj_all',A),('raw_only',Rr[~Rr.t.isin(set(A.t))])]:
        rs=[]
        for t,dd in zip(S.t,S.d):
            i=idx.get(t)
            if i is None: continue
            r=sim(i,1 if dd.lower().endswith('long') else -1,TR[k])
            if r is not None: rs.append((t.year,r))
        x=pd.DataFrame(rs,columns=['y','r'])
        out[name]=x
        print(f"{k} {name}: n={len(x)} meanR={x.r.mean():.3f} t={x.r.mean()/x.r.std()*np.sqrt(len(x)):.2f}")
