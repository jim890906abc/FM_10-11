import sys, pandas as pd, numpy as np, importlib.util
from decimal import Decimal
from datetime import datetime, timezone
sys.path.insert(0,'/home/test/Codex/factor_minier_topstepx_paper/vendor/factor_product')
sys.dont_write_bytecode=True
import factor_minier.types as T
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
R='/home/test/Codex/factor_minier_strategy_validation/runs/'
specs={
 'VPD':(R+'prompt-first-batch-20260824/prompt-mnq-15m-volume-price-divergence','VolumePriceDivergenceB218V1',dict(lookback_bars=4,divergence_fraction=0.25,breakout_fraction=0.1,min_body_fraction=0.35)),
 'PLAS':(R+'prelive-round-20260830-v1/prelive-r2-prompt-b-b760-r3','ClosePlasticityB760V1',dict(yield_floor=0.06,yield_count_floor=4,release_floor=0.18,direction_floor=0.60,breakout_fraction=0.003,min_body_fraction=0.075)),
 'PARA':(R+'new-candidates-20260901-v1/prelive-r3-prompt-b-b919-r1','ContradictionResolutionB919V3',dict(resolution_floor=0.28,edge_floor=0.78,breakout_fraction=0.0084,min_body_fraction=0.115,cooldown_bars=10)),
}
seg=pd.read_csv(P+'segment_offsets.csv')
seg['s']=pd.to_datetime(seg.active_start_timestamp_utc); seg['e']=pd.to_datetime(seg.active_end_timestamp_utc)
b=pd.read_csv(P+'MNQ_tv_official_badj_15min_bars.csv',dtype=str)
b=b[b.ts_event>='2021-06-27']
ts=pd.to_datetime(b.ts_event,utc=True)
offs=np.zeros(len(b))
for _,r in seg.iterrows():
    mask=(ts>=r.s)&(ts<r.e); offs[mask.values]=r.tv_official_badj_offset
b['off']=offs
def load(path,cls,params):
    spec=importlib.util.spec_from_file_location('m_'+cls,path+'/bundle/artifacts/builder/builder.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m,cls)(**params)
for k,(path,cls,params) in specs.items():
    fa=load(path,cls,params); fr=load(path,cls,params)
    sa=[];sr=[]
    for row,t,off in zip(b.itertuples(index=False),ts,b.off.values):
        dt=t.to_pydatetime()
        O,H,L,C,V=Decimal(row.open),Decimal(row.high),Decimal(row.low),Decimal(row.close),Decimal(row.volume)
        ba=T._FifteenMinuteBar(ts_event=dt,open=O,high=H,low=L,close=C,volume=V)
        d=Decimal(str(off))
        br=T._FifteenMinuteBar(ts_event=dt,open=O-d,high=H-d,low=L-d,close=C-d,volume=V)
        x=fa.on_bar(ba); y=fr.on_bar(br)
        if x is not None: sa.append((row.ts_event,str(x.direction)))
        if y is not None: sr.append((row.ts_event,str(y.direction)))
    base=pd.read_csv(path+'/bundle/artifacts/baseline_trades/baseline-trades.csv',usecols=['signal_ts','direction','session_date'])
    # baseline signal_ts appears to be bar close; builder ts_event is bar start
    bs=set(pd.to_datetime(base.signal_ts,utc=True)-pd.Timedelta(minutes=15))
    A=pd.DataFrame(sa,columns=['ts','d']); A['t']=pd.to_datetime(A.ts,utc=True)
    Rr=pd.DataFrame(sr,columns=['ts','d']); Rr['t']=pd.to_datetime(Rr.ts,utc=True)
    bs0=set(pd.to_datetime(base.signal_ts,utc=True)); hit=sum(1 for x in bs0 if x in set(A.t)); A.to_pickle(f"/tmp/mnqrev/sig_{k}_adj.pkl"); Rr.to_pickle(f"/tmp/mnqrev/sig_{k}_raw.pkl")
    sA=set(A.t); sR=set(Rr.t)
    early=lambda s:{x for x in s if x.year<=2022}
    print(f"{k}: adj-price signals={len(A)} raw-price signals={len(Rr)} | baseline trades={len(base)} matched to adj signals={hit} | "
          f"2021-22 adj={len(early(sA))} raw={len(early(sR))} raw-only={len(early(sR)-early(sA))} adj-only={len(early(sA)-early(sR))} | 2025-26 raw-only={len({x for x in sR-sA if x.year>=2025})}")
