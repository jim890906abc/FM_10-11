import sys, json, importlib.util, pandas as pd, numpy as np
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
spec=importlib.util.spec_from_file_location('vpl','/home/test/Codex/factor_minier/tools/research_scans/MNQ/15m/legacy_revalidation_v1/vpl025_builder.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
reg=json.load(open('/home/test/Codex/factor_minier/research/proposals/MNQ/15m/legacy_revalidation_v1/registrations/vpl025.registration.json'))
base=reg['variants'][0]['parameters']
b=pd.read_csv(P+'MNQ_tv_official_badj_15min_bars.csv',usecols=['ts_event','open','high','low','close','volume'])
b=b[b.ts_event>='2021-06-01'].reset_index(drop=True)
t=pd.to_datetime(b.ts_event,utc=True); ny=t.dt.tz_convert('America/New_York')
b['m']=(ny.dt.hour*60+ny.dt.minute).values; b['sess']=(ny+pd.Timedelta(hours=6)).dt.date.astype(str).values
f=pd.read_csv(P+'mnq_calendar_quality_flags.csv',usecols=['session_date','strict_eligible']); ok=set(f[f.strict_eligible].session_date)
ctx={'instrument':{'symbol':'MNQ','tick_size':0.25,'point_value':2.0}}
o,h,l,c,m,s=b.open.values,b.high.values,b.low.values,b.close.values,b.m.values,b.sess.values
def run(params):
    st=mod.initialize_state(params,ctx); ev=[]
    for i,row in enumerate(b.itertuples(index=False)):
        st,e=mod.on_bar(st,{'timestamp':row.ts_event,'session_id':row.sess,'open':row.open,'high':row.high,'low':row.low,'close':row.close,'volume':row.volume},params,ctx)
        if e: ev.append((i,e['stop_price']))
    return ev
def sim(i,stop,tr=0.8,mh=24):
    j=i+1
    if j>=len(b) or s[j]!=s[i] or s[i] not in ok: return None
    entry=o[j]+0.5; risk=entry-stop+0.5
    if risk<=0.5: return None
    tgt=entry+tr*risk+0.5; k=j
    while True:
        if s[k]!=s[j]: ex=c[k-1]-0.5; break
        if l[k]<=stop: ex=min(stop,o[k])-0.5; break
        if h[k]>=tgt: ex=tgt-0.5; break
        if k-j+1>=mh or m[k]+15>=945: ex=c[k]-0.5; break
        k+=1
    return (ex-entry)/risk-1.0/risk
def summ(ev,name):
    r=[(s[i],sim(i,st)) for i,st in ev]; r=pd.DataFrame([x for x in r if x[1] is not None],columns=['s','r'])
    print(f"{name}: n={len(r)} meanR={r.r.mean():.3f} t={r.r.mean()/r.r.std()*np.sqrt(len(r)):.2f} win={(r.r>0).mean():.2f}")
    return r
A=summ(run(base),'VPL025 as registered')
p2=dict(base); p2['exclude_prior_close_position_low']=2.0; p2['exclude_prior_close_position_high']=3.0
B=summ(run(p2),'without prior-close exclusion band')
X=B[~B.s.isin(set(A.s))]; print(f"  days only in no-exclusion run: n={len(X)} meanR={X.r.mean():.3f}")
p3=dict(base); p3['min_risk_fraction']=0.0; p3['max_risk_fraction']=1.0
C=summ(run(p3),'without % risk-fraction window')
X=C[~C.s.isin(set(A.s))]; print(f"  days only without risk window: n={len(X)} meanR={X.r.mean():.3f}")
p4=dict(p2); p4['min_risk_fraction']=0.0; p4['max_risk_fraction']=1.0
summ(run(p4),'without both')
for k,v in []: #('min_drive_atr',0.70),('min_drive_atr',1.0),('pullback_above_vwap_atr',0.15),('pullback_above_vwap_atr',0.40),('min_range_position',0.65),('min_range_position',0.80)]:
    q=dict(base); q[k]=v; summ(run(q),f'  sens {k}={v}')
D=summ(run(p4),'core-only by year'); D['y']=D.s.str[:4]; print(D.groupby('y').r.agg(['count','mean']).round(3).T.to_string())
A['y']=A.s.str[:4]; print(A.groupby('y').r.agg(['count','mean']).round(3).T.to_string())
