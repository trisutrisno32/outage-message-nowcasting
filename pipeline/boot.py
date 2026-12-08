import pandas as pd, numpy as np
rng=np.random.default_rng(42)
u=pd.read_csv('uy_mc_final.csv'); u['t']=(u.eaf_rt-u.eaf_ex)*100
fmap={'Fossil Hard coal','Fossil Brown coal/Lignite','Fossil Gas','Nuclear','Fossil Oil','Fossil Coal-derived gas'}
u['th']=u.ptype.isin(fmap)
def stats(d):
    th=d[d.th]
    return dict(t=d.t.mean(), gt5=(d.t.abs()>5).mean()*100, ph=d.phantom_TWh.sum(), late=d.late_TWh.sum(),
                ratio=d.phantom_TWh.sum()/d.late_TWh.sum(), gap=((th.eaf_ex-th.cf)*th.cap).sum()/th.cap.sum()*100,
                idle=(th.h_idle/th.h).mean()*100)
out=[]
for cc,d in u.groupby('cc'):
    units=d.unit.unique(); g={k:v for k,v in d.groupby('unit')}
    pt=stats(d); B=[]
    for b in range(1000):
        s=rng.choice(units,len(units),replace=True)
        B.append(stats(pd.concat([g[x] for x in s])))
    B=pd.DataFrame(B)
    for k,v in pt.items(): out.append(dict(cc=cc,stat=k,est=v,lo=B[k].quantile(.025),hi=B[k].quantile(.975)))
o=pd.DataFrame(out); o.to_csv('T10_bootstrap.csv',index=False)
print(o.pivot(index='stat',columns='cc',values=['est','lo','hi']).round(2).to_string())
