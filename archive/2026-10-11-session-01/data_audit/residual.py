import pandas as pd, numpy as np, json
pd.set_option("display.width",250)
summary={}
deg=pd.read_csv("out/degraded_dates_impact.csv")
for s in ["MNQ","MGC","MCL","MYM"]:
    d=pd.read_csv(f"out/{s}_tv_daily_compare.csv",index_col=0,parse_dates=True)
    bias=pd.read_csv(f"out/{s}_tv_segment_bias.csv",index_col=0)["median"]
    d["bias"]=d.seg.map(bias).fillna(0)
    for a in "ohlc": d["r_"+a]=d["d_"+a]-d.bias
    d["rmax"]=d[["r_o","r_h","r_l","r_c"]].abs().max(axis=1)
    d["degraded"]=d.index.strftime("%Y-%m-%d").isin(deg[(deg.sym==s)&(deg.ratio<0.95)].tdate)
    out={}
    for k in ["regular","merged_holiday","short_single"]:
        x=d[d.kind==k]
        out[k]=dict(n=len(x), exact=round(100*(x.rmax==0).mean(),2), le2=round(100*(x.rmax<=2).mean(),2), gt2=int((x.rmax>2).sum()))
    x=d
    out["all"]=dict(n=len(x), exact=round(100*(x.rmax==0).mean(),2), le2=round(100*(x.rmax<=2).mean(),2), gt2=int((x.rmax>2).sum()),
                    close_exact=round(100*(x.r_c==0).mean(),2), close_le2=round(100*(x.r_c.abs()<=2).mean(),2))
    summary[s]=out
    print("=====",s, json.dumps(out))
    bad=d[d.rmax>2].sort_values("rmax",ascending=False)
    print(bad[["o","h","l","c","open_t","high_t","low_t","close_t","r_o","r_h","r_l","r_c","n","kind","seg","degraded"]].head(30).to_string())
    d.to_csv(f"out/{s}_tv_daily_compare_residual.csv")
json.dump(summary,open("out/tv_residual_summary.json","w"),indent=1)
