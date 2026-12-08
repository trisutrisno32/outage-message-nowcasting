import pandas as pd, numpy as np
from linearmodels.panel import PanelOLS
import statsmodels.formula.api as smf
u=pd.read_csv('uy_mc_final.csv')
fmap={'Fossil Hard coal':'Coal','Fossil Brown coal/Lignite':'Lignite','Fossil Gas':'Gas','Fossil Coal-derived gas':'Gas','Nuclear':'Nuclear','Fossil Oil':'Oil'}
u['fuel']=u.ptype.map(fmap); u['gap']=(u.eaf_ex-u.cf)*100; u['t']=(u.eaf_rt-u.eaf_ex)*100
th=u[u.fuel.notna()].copy()
YRS=range(2016,2026); CC=['DE','IT','NL','PL']
for c in CC:
    for y in YRS: th[f'c{c}_{y}']=((th.cc==c)&(th.yr==y)).astype(float)
X=[f'c{c}_{y}' for c in CC for y in YRS]
d=th.set_index(['unit','yr'])
mA=PanelOLS(d.gap,d[X],entity_effects=True,weights=d.cap).fit(cov_type='clustered',cluster_entity=True)
B=pd.DataFrame({'b':mA.params,'lo':mA.conf_int().iloc[:,0],'hi':mA.conf_int().iloc[:,1]})
B['cc']=[i[1:3] for i in B.index]; B['yr']=[int(i[4:]) for i in B.index]
print('Model A: N',mA.nobs,'units',mA.entity_info['total'],'R2 within %.3f'%mA.rsquared_within)
print(B.pivot(index='yr',columns='cc',values='b').round(1))
# equality of trajectories across countries
R=[]
for y in YRS:
    for c in ['IT','NL','PL']: R.append(f'c{c}_{y} - cDE_{y} = 0')
w=mA.wald_test(formula=R); print('Equal trajectories test: stat %.1f df %d p %.2e'%(w.stat,w.df,w.pval))
w2=mA.wald_test(formula=['cDE_2021 + cDE_2022 - cDE_2019 - cDE_2020 = 0']); print('DE dip 2021-22 vs 2019-20: est %.1f'%((B.loc['cDE_2021','b']+B.loc['cDE_2022','b']-B.loc['cDE_2019','b']-B.loc['cDE_2020','b'])/2), 'p %.3g'%w2.pval)
B.to_csv('T11_panelA.csv')
# Model A2: fuel-year effects + country-year deviations (DE reference)
for f in ['Coal','Lignite','Gas','Nuclear','Oil']:
    for y in YRS: th[f'f{f}_{y}']=((th.fuel==f)&(th.yr==y)).astype(float)
F=[f'f{f}_{y}' for f in ['Coal','Lignite','Gas','Nuclear','Oil'] for y in YRS]
CY=[f'c{c}_{y}' for c in ['IT','NL','PL'] for y in YRS]
F=[x for x in F if th[x].sum()>0]; CY=[x for x in CY if th[x].sum()>0]
d=th.set_index(['unit','yr'])
mF=PanelOLS(d.gap,d[F],entity_effects=True,weights=d.cap,drop_absorbed=True).fit(cov_type='clustered',cluster_entity=True)
mA2=PanelOLS(d.gap,d[F+CY],entity_effects=True,weights=d.cap,drop_absorbed=True).fit(cov_type='clustered',cluster_entity=True)
cc=[x for x in CY if x in mA2.params.index]
w4=mA2.wald_test(formula=[f'{x} = 0' for x in cc])
print('Model A2: R2 within fuel-year only %.3f ; + country-year %.3f ; joint test country-year | fuel-year: stat %.1f df %d p %.2e'%(mF.rsquared_within,mA2.rsquared_within,w4.stat,w4.df,w4.pval))
# Model B: timing effect by country x period, pooled OLS, cluster by unit; base and excluding flagged events
def per(y): return 'P1 2015-18' if y<=2018 else ('P2 2019-23' if y<=2023 else 'P3 2024-25')
r=pd.read_csv('uy_reissue_365.csv'); r=r[r.h>=7000]; r['t']=(r.eaf_rt-r.eaf_ex)*100
out=[]
for lab,dd in [('base',u),('excl_late_versions',r)]:
    dd=dd.copy(); dd['p']=dd.yr.map(per); dd['g']=dd.cc+' '+dd.p
    m=smf.ols('t ~ 0 + C(g)',data=dd).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(dd.unit)[0]})
    ci=m.conf_int()
    for k in m.params.index: out.append(dict(sample=lab,group=k[5:-1],b=m.params[k],lo=ci.loc[k,0],hi=ci.loc[k,1],p=m.pvalues[k]))
O=pd.DataFrame(out); O.to_csv('T12_panelB.csv',index=False)
print(O.pivot(index='group',columns='sample',values='b').round(2)); print(O[O.group.str.startswith('PL')].round(3).to_string(index=False))
print(O[(O['sample']=='base')&(O.p<0.05)][['group','b','p']].round(3).to_string(index=False))
