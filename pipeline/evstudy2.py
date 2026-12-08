import pandas as pd, numpy as np, statsmodels.api as sm
P=pd.read_parquet('price_panel.parquet')[['cc','h','price','load','wind','solar','ym','how']]
E=pd.read_parquet('ev_days.parquet')
specs={'DE':(2015,2025),'NL':(2015,2025),'PL':(2020,2025),'IT':(2021,2025)}
R=[]
for cc,(y0,y1) in specs.items():
    df=P[(P.cc==cc)&(P.h.dt.year.between(y0,y1))].dropna().copy()
    X=sm.add_constant(pd.concat([df[['load','wind','solar']],pd.get_dummies(df.ym,drop_first=True,dtype=float),pd.get_dummies(df.how,drop_first=True,dtype=float)],axis=1))
    m=sm.OLS(df.price.values,X.values).fit(); df['res']=df.price-m.fittedvalues
    dd=df.groupby(df.h.dt.normalize()).res.mean().rename('r').to_frame(); dd.index.name='D'
    dd=dd.asfreq('D'); dd['dr']=dd.r-dd.r.shift(1); dd['dr_next']=dd.r.shift(-1)-dd.r; dd['cc']=cc
    R.append(dd.reset_index())
R=pd.concat(R)
out=[]
for W in [3,6,12,24]:
    e=E.copy()
    e['b']=np.where((e.delta>=-W)&(e.delta<0),e.gw,0.0); e['a']=np.where((e.delta>=0)&(e.delta<W),e.gw,0.0)
    g=e.groupby(['cc','D'])[['b','a']].sum().reset_index()
    for cc in specs:
        x=R[R.cc==cc].merge(g[g.cc==cc],on=['cc','D'],how='left').fillna({'b':0,'a':0}).dropna(subset=['dr'])
        m=sm.OLS(x.dr,sm.add_constant(x[['b','a']])).fit(cov_type='HAC',cov_kwds={'maxlags':7})
        t=m.t_test('b - a = 0')
        # placebo/next day: after-gate events should show at D+1
        x2=x.dropna(subset=['dr_next'])
        m2=sm.OLS(x2.dr_next,sm.add_constant(x2[['b','a']])).fit(cov_type='HAC',cov_kwds={'maxlags':7})
        out.append(dict(W=W,cc=cc,days=len(x),n_b=(x.b>0).sum(),n_a=(x.a>0).sum(),b=m.params['b'],b_lo=m.conf_int().loc['b',0],b_hi=m.conf_int().loc['b',1],
                        a=m.params['a'],a_lo=m.conf_int().loc['a',0],a_hi=m.conf_int().loc['a',1],diff=float(t.effect[0]),p_diff=float(t.pvalue),
                        a_next=m2.params['a'],a_next_p=m2.pvalues['a']))
O=pd.DataFrame(out); O.to_csv('T20_evstudy.csv',index=False)
pd.set_option('display.width',220); print(O.round(2).to_string(index=False))
