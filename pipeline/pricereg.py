import duckdb, pandas as pd, numpy as np, statsmodels.api as sm
c=duckdb.connect('data/derived/db.duckdb',read_only=True)
print(c.sql("select count(*) from av_da").fetchall(), c.sql("select count(*) from av_rt").fetchall(), c.sql("select count(*) from av_daf").fetchall())
d=c.sql("""select m.country cc, m.h, m.price, m.load_da/1000 load, m.wind_da/1000 wind, m.solar_da/1000 solar, u.*
 from mkt m join unav_ch u on u.cc=m.country and u.h=m.h where year(m.h) between 2015 and 2025""").df()
pln=(d.cc=='PL')&(d.h>=pd.Timestamp('2017-03-01 23:00'))&(d.h<pd.Timestamp('2019-11-19 23:00'))
d.loc[pln,'price']=d.loc[pln,'price']/4.3
d['U_stale']=d.U_removed-d.U_removed_nostale
d['ym']=d.h.dt.strftime('%Y-%m'); d['how']=d.h.dt.dayofweek*24+d.h.dt.hour; d['date']=d.h.dt.date.astype(str)
def fit(df, xs, label):
    df=df.dropna(subset=['price']+xs).copy()
    X=pd.concat([df[xs], pd.get_dummies(df.ym,prefix='ym',drop_first=True,dtype=float), pd.get_dummies(df.how,prefix='hw',drop_first=True,dtype=float)],axis=1)
    X=sm.add_constant(X)
    m=sm.OLS(df.price.values, X.values).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(df.date)[0]})
    names=list(X.columns); res={}
    for v in xs:
        i=names.index(v); res[v]=(m.params[i], m.bse[i], m.pvalues[i])
    return m, names, res, len(df)
specs={'DE':(2015,2025),'NL':(2015,2025),'PL':(2020,2025),'IT':(2021,2025)}
out=[]
for cc,(y0,y1) in specs.items():
    df=d[(d.cc==cc)&(d.h.dt.year>=y0)&(d.h.dt.year<=y1)]
    xs=['U_conf','U_removed','U_late','load','wind','solar']
    if cc=='PL': xs=['U_conf','U_removed_nostale','U_stale','U_late','load','wind','solar']
    m,names,res,n=fit(df,xs,cc)
    # tests
    R=lambda a,b: (lambda r: (r.fvalue if np.ndim(r.fvalue)==0 else float(r.fvalue), float(r.pvalue)))(m.f_test(np.eye(len(names))[[names.index(a)]]-np.eye(len(names))[[names.index(b)]]))
    rem='U_removed' if cc!='PL' else 'U_removed_nostale'
    f1=R('U_conf',rem); 
    for v,(b,se,p) in res.items(): out.append(dict(cc=cc,years=f'{y0}-{y1}',n=n,var=v,b=b,se=se,p=p))
    print(cc, y0, y1, 'n',n, {k:(round(v[0],2),round(v[1],2),round(v[2],4)) for k,v in res.items()}, 'test conf=removed F %.2f p %.3f'%f1, 'R2 %.3f'%m.rsquared)
pd.DataFrame(out).to_csv('T18_pricereg.csv',index=False)
d.to_parquet('price_panel.parquet')
