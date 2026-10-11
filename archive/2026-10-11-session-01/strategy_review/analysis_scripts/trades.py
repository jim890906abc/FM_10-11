import pandas as pd, numpy as np
R='/home/test/Codex/factor_minier_strategy_validation/runs/'
P={'VPD':R+'prompt-first-batch-20260824/prompt-mnq-15m-volume-price-divergence',
   'PLAS':R+'prelive-round-20260830-v1/prelive-r2-prompt-b-b760-r3',
   'WOSS':R+'prelive-round-20260830-v1/prelive-r2-prompt-a-b574-r1',
   'PARA':R+'new-candidates-20260901-v1/prelive-r3-prompt-b-b919-r1'}
out={}
for k,p in P.items():
    t=pd.read_csv(p+'/bundle/artifacts/baseline_trades/baseline-trades.csv')
    t['sig']=pd.to_datetime(t.signal_ts,utc=True)
    t['ny']=t.sig.dt.tz_convert('America/New_York')
    t['hr']=t.ny.dt.hour
    t['rth']=((t.ny.dt.hour*60+t.ny.dt.minute)>=570)&((t.ny.dt.hour*60+t.ny.dt.minute)<960)
    t['y']=t.session_date.str[:4]
    out[k]=t
    print('=====',k,len(t),'mean',round(t.net_r.mean(),3),'win',round((t.net_r>0).mean(),3))
    print(' dir',t.direction.value_counts().to_dict(),' meanR by dir',t.groupby('direction').net_r.mean().round(3).to_dict())
    print(' exit',t.exit_reason.value_counts().to_dict())
    print(' RTH frac',round(t.rth.mean(),2),' meanR RTH',round(t[t.rth].net_r.mean(),3),' nonRTH',round(t[~t.rth].net_r.mean(),3), 'n nonRTH',(~t.rth).sum())
    print(' hour counts',t.hr.value_counts().sort_index().to_dict())
    print(' weekday',t.ny.dt.weekday.value_counts().sort_index().to_dict())
    print(' qty',t.quantity.describe()[['min','50%','max']].to_dict(), ' risk/contract med',round((t.initial_risk_usd/t.quantity).median(),1))
    # top-5 trade contribution
    s=t.net_r.sort_values(ascending=False)
    print(' total R',round(t.net_r.sum(),2),' minus top5',round(s.iloc[5:].sum(),2),' minus top10',round(s.iloc[10:].sum(),2))
    # mean R with t-stat
    print(' tstat per trade', round(t.net_r.mean()/t.net_r.std()*np.sqrt(len(t)),2))
pd.to_pickle(out,'/tmp/mnqrev/trades.pkl')
