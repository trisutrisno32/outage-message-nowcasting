import duckdb, pandas as pd, numpy as np, statsmodels.api as sm, statsmodels.formula.api as smf
c=duckdb.connect('data/derived/db.duckdb',read_only=True)
# first versions of forced events, thermal units, with MW lost averaged over each UTC day it covers
ev=c.sql("""with v1 as (select ev, any_value(unit) unit, any_value(cc) cc, min(pub) p1, min(ts0) s, max(ts1) e, min(cap) cap, any_value(typ) typ
   from outv where atype='GENERATION' and ver=(select min(ver) from outv o2 where o2.ev=outv.ev) group by ev)
 select v1.*, coalesce(m.mcap,k.q999) K from v1 join capall k using(unit) left join mcap_uy m on m.unit=v1.unit and m.yr=year(v1.s)
 where v1.typ='Forced' and k.ptype in ('Fossil Hard coal','Fossil Brown coal/Lignite','Nuclear','Fossil Gas','Fossil Oil','Fossil Coal-derived gas')
   and year(v1.s) between 2015 and 2025""").df()
print(len(ev))
ev['dmw']=(ev.K-ev.cap.clip(lower=0)).clip(lower=0, upper=None)
ev=ev[ev.dmw>=50].copy()
# expand to UTC days covered
rows=[]
for r in ev.itertuples():
    d0=r.s.normalize(); d1=(r.e - pd.Timedelta(seconds=1)).normalize()
    for D in pd.date_range(d0,d1,freq='D'):
        ov=(min(r.e,D+pd.Timedelta(days=1))-max(r.s,D)).total_seconds()/3600
        if ov<=0: continue
        G=D-pd.Timedelta(hours=13)
        rows.append((r.cc,D,(r.p1-G).total_seconds()/3600, r.dmw*ov/24/1000))
E=pd.DataFrame(rows,columns=['cc','D','delta','gw'])
E.to_parquet('ev_days.parquet'); print(len(E), E.delta.describe())
