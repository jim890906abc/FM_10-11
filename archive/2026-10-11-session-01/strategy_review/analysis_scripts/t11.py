import sys, pandas as pd, numpy as np, importlib.util
from decimal import Decimal
sys.path.insert(0,'/home/test/Codex/factor_minier_topstepx_paper/vendor/factor_product')
import factor_minier.types as T
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
path='/home/test/Codex/factor_minier_strategy_validation/runs/prelive-round-20260830-v1/prelive-r2-prompt-a-b574-r1'
spec=importlib.util.spec_from_file_location('woss',path+'/bundle/artifacts/builder/builder.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
fac=mod.PureAiBatch574Slot01Factor(context_bars=10,min_week_open_swing_spacing_v5=0.09,min_body_fraction=0.58,min_break_fraction=0.11)
b=pd.read_csv(P+'MNQ_tv_official_badj_5min_bars.csv',dtype=str)
b=b[b.ts_event>='2021-06-27'].reset_index(drop=True)
ts=pd.to_datetime(b.ts_event,utc=True)
sig=[]
for i,(row,t) in enumerate(zip(b.itertuples(index=False),ts)):
    br=T.Bar(ts_event=t.to_pydatetime(),open=Decimal(row.open),high=Decimal(row.high),low=Decimal(row.low),close=Decimal(row.close),volume=Decimal(row.volume))
    x=fac.on_bar(br)
    if x is not None: sig.append((i,t,1 if str(x.direction).lower().endswith('long') else -1,float(x.raw_stop),float(x.signal_price)))
S=pd.DataFrame(sig,columns=['i','t','d','stop','px'])
S.to_pickle('/tmp/mnqrev/sig_WOSS.pkl')
print('raw builder signals',len(S))
base=pd.read_csv(path+'/bundle/artifacts/baseline_trades/baseline-trades.csv',usecols=['signal_ts'])
bs=set(pd.to_datetime(base.signal_ts,utc=True)); print('baseline matched',sum(1 for x in bs if x in set(S.t)),'of',len(bs))
