import pandas as pd, numpy as np
out=pd.read_pickle('/tmp/mnqrev/trades.pkl')
v=pd.read_csv('/home/test/Codex/factor_minier/research/results/MNQ/15m/legacy-diagnostics/c555c814e37efd67c6910306944a6d188da35ae93a85a2fc5080645792170671/base/trades.csv',usecols=['session_id','direction','signal_timestamp','entry_timestamp','exit_timestamp','r','exit_reason'])
v=v.rename(columns={'session_id':'session_date','signal_timestamp':'signal_ts','entry_timestamp':'entry_ts','exit_timestamp':'exit_ts','r':'net_r'})
out['VPL']=v
for k,t in out.items():
    t['en']=pd.to_datetime(t.entry_ts,utc=True); t['ex']=pd.to_datetime(t.exit_ts,utc=True)
keys=['VPL','VPD','PLAS','WOSS','PARA']
print('pairwise: same session&dir count / time-overlapping trades count')
for i,a in enumerate(keys):
    for b in keys[i+1:]:
        A=out[a];B=out[b]
        sd=A.merge(B,on=['session_date','direction'])
        ov=0; same=0
        for _,x in A.iterrows():
            m=B[(B.en<x.ex)&(B.ex>x.en)]
            if len(m): ov+=1
            if len(B[(B.en==x.en)]): same+=1
        print(f'{a:5s}-{b:5s} sameSessDir={len(sd):3d} timeOverlap={ov:3d} sameEntryBar={same:3d}  (nA={len(A)}, nB={len(B)})')
# session-level daily R correlation
allr=[]
for k in keys:
    s=out[k].groupby('session_date').net_r.sum().rename(k); allr.append(s)
D=pd.concat(allr,axis=1).fillna(0)
print(D.corr().round(2))
# union combined: any concurrency counts across all
ev=[]
for k in keys:
    for _,x in out[k].iterrows(): ev.append((x.en,x.ex,k,x.net_r))
ev.sort()
# simulate single-slot priority by rank (VPL 10, VPD 150, PLAS 180, WOSS 190, PARA 200) naive: first-come by entry time, ties by rank
rank={'VPL':10,'VPD':150,'PLAS':180,'WOSS':190,'PARA':200}
ev.sort(key=lambda e:(e[0],rank[e[2]]))
busy=None; taken=[]; skipped=[]
for en,ex,k,r in ev:
    if busy is not None and en<busy: skipped.append((k,r)); continue
    taken.append((k,r)); busy=ex
T=pd.DataFrame(taken,columns=['k','r']); S=pd.DataFrame(skipped,columns=['k','r'])
print('one-slot MNQ-only sim: taken',len(T),'sumR',round(T.r.sum(),1),'meanR',round(T.r.mean(),3),'| skipped',len(S),'skipped meanR',round(S.r.mean(),3))
print(T.groupby('k').r.agg(['count','mean']).round(3)); print(S.groupby('k').r.agg(['count','mean']).round(3))
