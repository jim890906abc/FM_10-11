import json, pandas as pd, numpy as np, sys
R="/home/test/Codex/factor_minier/data/"
jobs={"MNQ":"raw_imports/factor_minier_raw_20260711_6e44c77f/raw/databento/MNQ/batch_downloads/GLBX-20260711-QMQG3T4TMA",
      "MGC":"official/MGC/GLBX-20260717-K5KJLYN9CY","MCL":"official/MCL/GLBX-20260717-V3AFBFDQWK","MYM":"official/MYM/GLBX-20260805-RUC7SWQLL3"}
rows=[]
for s,j in jobs.items():
    c=pd.DataFrame(json.load(open(R+j+"/condition.json")))
    bad=c[c.condition!="available"]
    d=pd.read_csv(f"out/{s}_tv_daily_compare.csv",index_col=0,parse_dates=True)
    med=d.n.rolling(21,center=True,min_periods=5).median()
    allsess=set(d.index)
    for _,r in bad.iterrows():
        D=pd.Timestamp(r.date)
        if D.dayofweek==5: continue  # Saturday: no futures session
        for td in [D, D+pd.Timedelta(days=1)]:
            if td in allsess:
                x=d.loc[td]
                rows.append(dict(sym=s,utc_date=r.date,cond=r.condition,tdate=str(td.date()),bars=int(x.n),
                                 typical=float(med.loc[td]),ratio=round(x.n/med.loc[td],2),kind=x.kind,
                                 tv_maxabs=int(max(abs(x.d_o),abs(x.d_h),abs(x.d_l),abs(x.d_c))),
                                 d_o=int(x.d_o),d_h=int(x.d_h),d_l=int(x.d_l),d_c=int(x.d_c)))
out=pd.DataFrame(rows).drop_duplicates(["sym","tdate"])
out.to_csv("out/degraded_dates_impact.csv",index=False)
print(out[(out.ratio<0.9)|(out.tv_maxabs>2)].to_string(index=False))
