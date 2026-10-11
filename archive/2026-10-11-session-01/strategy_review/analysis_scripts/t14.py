import sys, pandas as pd, numpy as np, importlib.util
from decimal import Decimal
sys.path.insert(0,'/home/test/Codex/factor_minier_topstepx_paper/vendor/factor_product')
import factor_minier.types as T
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
R='/home/test/Codex/factor_minier_strategy_validation/runs/'
b=pd.read_csv(P+'MNQ_tv_official_badj_15min_bars.csv',dtype=str); b=b[b.ts_event>='2021-06-27']
ts=[x.to_pydatetime() for x in pd.to_datetime(b.ts_event,utc=True)]
bars=[T._FifteenMinuteBar(ts_event=t,open=Decimal(r.open),high=Decimal(r.high),low=Decimal(r.low),close=Decimal(r.close),volume=Decimal(r.volume)) for t,r in zip(ts,b.itertuples(index=False))]
def load(path,cls):
    spec=importlib.util.spec_from_file_location('m'+cls,path+'/bundle/artifacts/builder/builder.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return getattr(m,cls)
def count(cls,params):
    f=cls(**params); out=set()
    for x in bars:
        s=f.on_bar(x)
        if s is not None: out.add(x.ts_event)
    return out
PL=load(R+'prelive-round-20260830-v1/prelive-r2-prompt-b-b760-r3','ClosePlasticityB760V1')
base=dict(yield_floor=0.06,yield_count_floor=4,release_floor=0.18,direction_floor=0.60,breakout_fraction=0.003,min_body_fraction=0.075)
s0=count(PL,base); print('PLAS base signals',len(s0))
for k,v in [('breakout_fraction',1e-9),('min_body_fraction',1e-9),('direction_floor',0.51),('direction_floor',0.74)]:
    p=dict(base); p[k]=v; s=count(PL,p); print(f'  PLAS {k}={v}: {len(s)} signals, identical={s==s0}, added={len(s-s0)}')
PA=load(R+'new-candidates-20260901-v1/prelive-r3-prompt-b-b919-r1','ContradictionResolutionB919V3')
base=dict(resolution_floor=0.28,edge_floor=0.78,breakout_fraction=0.0084,min_body_fraction=0.115,cooldown_bars=10)
s0=count(PA,base); print('PARA base signals',len(s0))
for k,v in [('breakout_fraction',1e-9),('min_body_fraction',1e-9)]:
    p=dict(base); p[k]=v; s=count(PA,p); print(f'  PARA {k}={v}: {len(s)} signals, identical={s==s0}, added={len(s-s0)}')
