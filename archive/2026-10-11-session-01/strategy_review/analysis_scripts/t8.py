import pandas as pd, numpy as np, sys
P='/home/test/Codex/factor_minier/data/official/MNQ/mnq_tv_official_badj_close2close_20190414_20260630_ny1800_v1/'
tf=int(sys.argv[1]); N=int(sys.argv[2]); TR=float(sys.argv[3]); MH=int(sys.argv[4]); BODY=float(sys.argv[5])
fn={15:'MNQ_tv_official_badj_15min_bars.csv',5:'MNQ_tv_official_badj_5min_bars.csv'}[tf]
b=pd.read_csv(P+fn,usecols=['ts_event','open','high','low','close'],dtype={'open':'float64','high':'float64','low':'float64','close':'float64'})
ts=pd.to_datetime(b.ts_event,utc=True).dt.tz_convert('America/New_York')
m=(ts.dt.hour*60+ts.dt.minute).values
sess=(ts+pd.Timedelta(hours=6)).dt.date.astype(str).values  # 18:00 roll -> next day
f=pd.read_csv(P+'mnq_calendar_quality_flags.csv',usecols=['session_date','strict_eligible'])
ok=set(f[f.strict_eligible].session_date)
keep=np.array([s in ok for s in sess])
o,h,l,c=b.open.values,b.high.values,b.low.values,b.close.values
n=len(b); res=[]
i=N
tsv=ts.values
while i<n-1:
    if not keep[i] or sess[i-N]!=sess[i] or sess[i+1]!=sess[i] or (945<=m[i]+tf<=1080 and m[i]>=945-tf) :
        i+=1; continue
    # contiguity check
    if (tsv[i]-tsv[i-N]).astype('timedelta64[m]').astype(int)!=N*tf: i+=1; continue
    hh=h[i-N:i].max(); ll=l[i-N:i].min(); rng=h[i]-l[i]
    if rng<=0: i+=1; continue
    body=abs(c[i]-o[i])/rng
    d=0
    if c[i]>hh and c[i]>o[i] and body>=BODY and (c[i]-l[i])>=0.0033*c[i]: d=1; stop=l[i]
    elif c[i]<ll and c[i]<o[i] and body>=BODY and (h[i]-c[i])>=0.0033*c[i]: d=-1; stop=h[i]
    if d==0: i+=1; continue
    j=i+1
    if 945<=m[j]<1080: i+=1; continue
    entry=o[j]+0.5*d
    risk=(entry-stop)*d+0.5
    if risk<=0.5: i+=1; continue
    tgt=entry+d*TR*risk+0.5*d  # need net TR after exit slip
    exitp=None; k=j
    while True:
        if sess[k]!=sess[j]: exitp=c[k-1]-0.5*d; break
        # stop first
        if (d==1 and l[k]<=stop) or (d==-1 and h[k]>=stop):
            exitp=(min(stop,o[k]) if d==1 else max(stop,o[k]))-0.5*d; break
        if (d==1 and h[k]>=tgt) or (d==-1 and l[k]<=tgt):
            exitp=tgt-0.5*d; break
        if k-j+1>=MH or m[k]+tf>=945 and m[k]<1080:
            exitp=c[k]-0.5*d; break
        k+=1
        if k>=n: exitp=c[k-1]; break
    r=((exitp-entry)*d)/risk - 1.5/(2*risk)  # ~$1 commission + rounding approx
    res.append((sess[i],d,r,m[i]))
    i=k+1
R=pd.DataFrame(res,columns=['s','d','r','m'])
R['y']=R.s.str[:4]
def st(x): return f"n={len(x)} meanR={x.r.mean():.3f} t={x.r.mean()/x.r.std()*np.sqrt(len(x)):.2f}" if len(x)>2 else f"n={len(x)}"
print(f"generic {tf}m N={N} TR={TR} MH={MH} body>={BODY}: ALL {st(R)} | long {st(R[R.d==1])} | short {st(R[R.d==-1])}")
print('  by year:',R.groupby('y').r.agg(['count','mean']).round(2).T.to_dict())
