import pandas as pd, numpy as np
from scipy.stats import norm, skew, kurtosis
out=pd.read_pickle('/tmp/mnqrev/trades.pkl')
v=pd.read_csv('/home/test/Codex/factor_minier/research/results/MNQ/15m/legacy-diagnostics/c555c814e37efd67c6910306944a6d188da35ae93a85a2fc5080645792170671/base/trades.csv',usecols=['session_id','r']).rename(columns={'session_id':'session_date','r':'net_r'})
out['VPL']=v
T=1180
def dsr(sr,g3,g4,T,N):
    if N<=1: sr0=0
    else:
        e=np.euler_gamma; s=1/np.sqrt(T-1)
        sr0=s*((1-e)*norm.ppf(1-1/N)+e*norm.ppf(1-1/(N*np.e)))
    z=(sr-sr0)*np.sqrt(T-1)/np.sqrt(1-g3*sr+(g4-1)/4*sr**2)
    return norm.cdf(z), sr0
print('strategy  SR/session  annSR  | DSR prob for N= 1, 100, 1000, 12600, 63000')
for k,t in out.items():
    s=t.groupby('session_date').net_r.sum()
    T_=1186 if k=='VPL' else 1180
    x=np.concatenate([s.values,np.zeros(T_-len(s))])
    sr=x.mean()/x.std(ddof=1); g3=skew(x); g4=kurtosis(x,fisher=False)
    row=[dsr(sr,g3,g4,T_,N) for N in [1,100,1000,12600,63000]]
    print(f"{k:5s} {sr:.4f} {sr*np.sqrt(252):.2f} | "+"  ".join(f"{p:.3f}(SR0={s0:.3f})" for p,s0 in row))
# haircut: what mean R would be needed; simple Bonferroni on per-trade t
for k,t in out.items():
    n=len(t); m=t.net_r.mean(); sd=t.net_r.std(); tt=m/sd*np.sqrt(n)
    for N in [100,12600]:
        crit=norm.ppf(1-0.05/N)
        print(f"{k} N={N}: per-trade t={tt:.2f} vs Bonferroni crit {crit:.2f}; implied haircut meanR = {max(0,(tt-crit))*sd/np.sqrt(n):.3f}")
