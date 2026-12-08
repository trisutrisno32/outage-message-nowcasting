import duckdb, pandas as pd, numpy as np, statsmodels.api as sm
c=duckdb.connect('data/derived/db.duckdb',read_only=True)
d=c.sql("""select m.country cc, m.h, m.price, m.load_da/1000 load, m.wind_da/1000 wind, m.solar_da/1000 solar, u.*
 from mkt m join unav_t u on u.cc=m.country and u.h=m.h where year(m.h) between 2015 and 2025""").df()
pln=(d.cc=='PL')&(d.h>=pd.Timestamp('2017-03-01 23:00'))&(d.h<pd.Timestamp('2019-11-19 23:00')); d.loc[pln,'price']/=4.3
d['P_stale']=d.P_removed-d.P_removed_nostale
d['ym']=d.h.dt.strftime('%Y-%m'); d['how']=d.h.dt.dayofweek*24+d.h.dt.hour; d['date']=d.h.dt.date.astype(str)
def fit(df, xs):
    df=df.dropna(subset=['price']+xs).copy()
    X=sm.add_constant(pd.concat([df[xs], pd.get_dummies(df.ym,prefix='ym',drop_first=True,dtype=float), pd.get_dummies(df.how,prefix='hw',drop_first=True,dtype=float)],axis=1))
    m=sm.OLS(df.price.values, X.values).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(df.date)[0]})
    return m, list(X.columns), len(df)
def diff(m,names,a,b):
    r=np.zeros(len(names)); r[names.index(a)]=1; r[names.index(b)]=-1; t=m.t_test(r); return float(t.effect[0]), float(t.pvalue)
specs={'DE':(2015,2025),'NL':(2015,2025),'PL':(2020,2025),'IT':(2021,2025)}
out=[]
for excl in [False, True]:
  for cc,(y0,y1) in specs.items():
    df=d[(d.cc==cc)&(d.h.dt.year.between(y0,y1))]
    if excl: df=df[~df.h.dt.year.isin([2021,2022])]
    xs=['F_conf','F_late','F_removed','P_conf','P_late','P_removed','load','wind','solar']
    if cc=='PL': xs=['F_conf','F_late','F_removed','P_conf','P_late','P_removed_nostale','P_stale','load','wind','solar']
    m,names,n=fit(df,xs)
    dfl=diff(m,names,'F_conf','F_late')
    tag='excl2021-22' if excl else 'main'
    for v in xs:
        i=names.index(v); out.append(dict(spec=tag,cc=cc,years=f'{y0}-{y1}',n=n,var=v,b=m.params[i],se=m.bse[i],p=m.pvalues[i],lo=m.conf_int()[i][0],hi=m.conf_int()[i][1]))
    out.append(dict(spec=tag,cc=cc,years=f'{y0}-{y1}',n=n,var='F_conf-F_late',b=dfl[0],p=dfl[1]))
    if cc=='PL': out.append(dict(spec=tag,cc=cc,years=f'{y0}-{y1}',n=n,var='P_removed_nostale-P_stale',b=diff(m,names,'P_removed_nostale','P_stale')[0],p=diff(m,names,'P_removed_nostale','P_stale')[1]))
O=pd.DataFrame(out); O.to_csv('T19_pricereg_type.csv',index=False)
pd.set_option('display.width',200)
for tag in ['main','excl2021-22']:
    print(tag); print(O[O.spec==tag].pivot_table(index='var',columns='cc',values='b').round(2))
    print(O[O.spec==tag].pivot_table(index='var',columns='cc',values='p').round(3))
