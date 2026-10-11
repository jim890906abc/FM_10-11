import pandas as pd, numpy as np
out=pd.read_pickle('/tmp/mnqrev/trades.pkl')
for k in ['VPD','PLAS','WOSS','PARA']:
    t=out[k]
    print('==',k)
    print(t.pivot_table(index='y',columns='direction',values='net_r',aggfunc=['count','mean']).round(2).to_string())
# paradox value sign scan
import itertools
neg=0;tot=0;mn=9
for cl in np.linspace(0,1,101):
    for ol in np.linspace(0,1,101):
        b=cl-ol; e=2*cl-1
        v=b*e+e/3+(b-e)/4
        tot+=1
        if v<0: neg+=1
        mn=min(mn,v)
print('paradox value<0 fraction over (CL,OL) grid',neg/tot,'min value',mn)
# what fraction of strongly bearish bars yield positive value
c=0;p=0
for cl in np.linspace(0,0.3,31):
    for ol in np.linspace(0.7,1,31):
        b=cl-ol; e=2*cl-1; v=b*e+e/3+(b-e)/4
        c+=1; p+= v>0
print('bearish bars (close in bottom30%, open in top30%): frac value>0', p/c)
