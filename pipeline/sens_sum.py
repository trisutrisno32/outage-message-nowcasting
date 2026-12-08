import pandas as pd, numpy as np
from scipy.stats import spearmanr
u=pd.read_csv('sens_uy.csv'); u=u[u.h>=7000]
fmap={'Fossil Hard coal':'Coal','Fossil Brown coal/Lignite':'Lignite','Fossil Gas':'Gas','Nuclear':'Nuclear','Fossil Oil':'Oil','Fossil Coal-derived gas':'Gas'}
u['thermal']=u.ptype.isin(fmap)
rows=[]
for v,lab in [('q999','Proksi q99,9 (dasar)'),('q99','Proksi q99'),('gmax','Generasi maksimum'),('cinst','Kapasitas terpasang bila ada')]:
  for cc,d in u.groupby('cc'):
    t=(d[f'eaf_rt_{v}']-d[f'eaf_ex_{v}'])*100
    th=d[d.thermal]
    gap=((th[f'eaf_ex_{v}']-th[f'cf_{v}'])*th.cap).sum()/th.cap.sum()*100
    rows.append(dict(varian=lab,cc=cc,EAF_ex=d[f'eaf_ex_{v}'].mean()*100,t_mean=t.mean(),gt5=(t.abs()>5).mean()*100,gap_thermal=gap))
S=pd.DataFrame(rows); print(S.pivot(index='varian',columns='cc',values=['EAF_ex','t_mean','gt5','gap_thermal']).round(1).to_string())
# DE-only units with installed capacity: base vs installed, unit-year level
d=u[u.has_inst]
for k in ['eaf_ex','eaf_rt']:
  x=(d[f'{k}_cinst']-d[f'{k}_q999'])*100; print(k,'installed-vs-proxy n',len(d),'median|d| %.2f p90 %.2f'%(x.abs().median(),x.abs().quantile(.9)))
print('rank corr eaf_ex proxy vs installed: %.3f'%spearmanr(d.eaf_ex_q999,d.eaf_ex_cinst).statistic)
tt=(d.eaf_rt_cinst-d.eaf_ex_cinst)-(d.eaf_rt_q999-d.eaf_ex_q999); print('timing effect change median|d| pp %.3f p90 %.3f'%((tt*100).abs().median(),(tt*100).abs().quantile(.9)))
# thresholds (thermal, share of hours, by country)
th=u[u.thermal]; R=[]
for o in [1,5,10,50]:
  for r in ['0p5','1','5','10']:
    for cc,d in th.groupby('cc'):
      R.append(dict(o=o,r=r,cc=cc,idle=(d[f'idle_o{o}_r{r}']/d.h).mean()*100,out=(d[f'out_o{o}']/d.h).mean()*100,run=(d[f'run_r{r}']/d.h).mean()*100,gio=(d[f'gio_o{o}']/d.h).mean()*100))
R=pd.DataFrame(R); R.to_csv('T5_thresholds.csv',index=False); S.to_csv('T6_capacity.csv',index=False)
print(R.pivot_table(index=['o','r'],columns='cc',values='idle').round(1))
print(R[R.r=='1'].pivot_table(index='o',columns='cc',values=['out','gio']).round(2))
# ranking of countries by idle share stable?
rk=R.groupby(['o','r']).apply(lambda d: ''.join(d.sort_values('idle',ascending=False).cc)); print(rk.value_counts())
# idle share trend direction stable? per year DE/PL/IT/NL for extreme combos
for o,r in [(5,'1'),(1,'0p5'),(50,'10')]:
  y=th.groupby(['yr','cc']).apply(lambda d:(d[f'idle_o{o}_r{r}']/d.h).mean()*100).unstack().round(1)
  print(o,r); print(y.loc[[2015,2019,2022,2025]])
