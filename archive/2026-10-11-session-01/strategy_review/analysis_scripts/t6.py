import pandas as pd, numpy as np
out=pd.read_pickle('/tmp/mnqrev/trades.pkl')
for k,t in out.items():
    a=t[t.y!='2022']; b=t[t.y=='2022']
    # also 2023-07 onwards
    c=t[t.session_date>='2025-01-01']
    def st(x): return f"n={len(x)} meanR={x.net_r.mean():.3f} t={x.net_r.mean()/x.net_r.std()*np.sqrt(len(x)):.2f}"
    print(f"{k:5s} 2022: {st(b)} | ex-2022: {st(a)} | 2025-26 ('confirmation' window): {st(c)}")
    # discovery/validation/confirmation windows per batch manifest
    d=t[t.session_date<='2022-12-31']; v=t[(t.session_date>='2023-01-01')&(t.session_date<='2024-12-31')]
    print(f"       disc(<=2022): {st(d)} | valid(2023-24): {st(v)}")
