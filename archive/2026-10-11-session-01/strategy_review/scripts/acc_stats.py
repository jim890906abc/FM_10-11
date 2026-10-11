import pandas as pd, sys, glob, numpy as np
base = glob.glob('/home/test/Codex/factor_minier/research/results/MCL/15m/legacy-diagnostics/mcl15-main-shared-core-v2/*/accepted_trades/')[0]
def stats(df):
    w = df[df.r>0]; l = df[df.r<=0]
    pf = w.pnl.sum()/-l.pnl.sum() if len(l) and l.pnl.sum()<0 else float('nan')
    return dict(n=len(df), pnl=round(df.pnl.sum()), avgR=round(df.r.mean(),3), sumR=round(df.r.sum(),1), win=round((df.r>0).mean()*100,1), pf=round(pf,2), t=round(df.r.mean()/df.r.std()*np.sqrt(len(df)),2) if len(df)>2 else None)
for m in ['RVM2305','ECF7304']:
    df = pd.read_csv(base+m+'.csv')
    df['year']=df.session_id.str[:4]
    print('=====',m, stats(df))
    print(df.groupby('year').apply(lambda g: pd.Series(stats(g))).to_string())
    print(df.groupby('direction').apply(lambda g: pd.Series(stats(g))).to_string())
    print(df.groupby('exit_reason').apply(lambda g: pd.Series(stats(g))).to_string())
    def win(s):
        if s<'2021-09-01': return '0_pre'
        if s<'2024-01-01': return '1_disc'
        if s<'2025-04-01': return '2_val'
        return '3_conf'
    df['win']=df.session_id.apply(win)
    print(df.groupby('win').apply(lambda g: pd.Series(stats(g))).to_string())
    # cost sensitivity: extra 1 tick per side + $0.5/side
    extra = (2*1.0 + 1.0)*df.quantity
    df2=df.copy(); df2['pnl']=df.pnl-extra; df2['r']=df2.pnl/df.initial_risk
    print('extra cost (1 tick/side more + $0.5/side):', stats(df2))
    print('qty median', df.quantity.median(), 'risk median', df.initial_risk.median(), 'stop dist median $', ((df.entry_price-df.stop_order_price).abs()).median())
