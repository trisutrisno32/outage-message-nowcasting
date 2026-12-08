import pandas as pd, numpy as np, duckdb
from scipy.stats import spearmanr
u=pd.read_csv('uy4.csv'); u=u[(u.h>=7000)&(u.yr<=2025)].copy()
u['t']=(u.eaf_rt-u.eaf_ex)*100; u['gap']=(u.eaf_ex-u.cf)*100
fmap={'Fossil Hard coal':'Coal','Fossil Brown coal/Lignite':'Lignite','Fossil Gas':'Gas','Nuclear':'Nuclear',
 'Fossil Oil':'Oil','Hydro Pumped Storage':'Pumped hydro','Hydro Water Reservoir':'Hydro','Hydro Run-of-river and poundage':'Hydro',
 'Fossil Coal-derived gas':'Gas'}
u['fuel']=u.ptype.map(fmap).fillna('Other')
print(u.ptype.value_counts().head(20))
H=lambda d: pd.Series({'unit_years':len(d),'units':d.unit.nunique(),
  'EAF_ex':d.eaf_ex.mean()*100,'EAF_rt':d.eaf_rt.mean()*100,'CF':d.cf.mean()*100,'gap':d.gap.mean(),
  't_mean':d.t.mean(),'t_med':d.t.median(),'abs_t_gt1':(d.t.abs()>1).mean()*100,'abs_t_gt5':(d.t.abs()>5).mean()*100,
  'rho_rank':spearmanr(d.eaf_ex,d.eaf_rt).statistic,
  'sh_run':(d.h_run/d.h).mean()*100,'sh_out':(d.h_out_ex/d.h).mean()*100,'sh_fout':(d.h_fout_ex/d.h).mean()*100,
  'sh_idle':(d.h_idle_ex/d.h).mean()*100,'gen_in_out':(d.h_gen_in_out_ex/d.h).mean()*100})
T1=u.groupby('cc').apply(H).round(2); print(T1.T)
T2=u[u.fuel.isin(['Coal','Lignite','Gas','Nuclear','Hydro','Pumped hydro'])].groupby(['cc','fuel']).apply(H).round(2)
print(T2[['unit_years','EAF_ex','CF','gap','t_mean','abs_t_gt5','sh_run','sh_idle','sh_out','gen_in_out']])
T3=u.groupby(['cc','yr']).apply(H).round(2)
print(T3[['unit_years','EAF_ex','CF','gap','t_mean','abs_t_gt5']].unstack(0).round(1))
T1.to_csv('T1_country.csv'); T2.to_csv('T2_country_fuel.csv'); T3.to_csv('T3_country_year.csv'); u.to_csv('uy_final.csv',index=False)
