import duckdb, pandas as pd, re, unicodedata
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
c.execute("""create or replace table capv as select unit, any_value(cc) cc, any_value(name) name, any_value(ptype) ptype,
  quantile_cont(g,0.999) q999, quantile_cont(g,0.99) q99, max(g) gmax from gen_h where g>0 group by 1""")
# curator IC for DE (median per unit-year -> per unit median)
c.execute("""create or replace table cur_ic as select EICCode unit, year(DateTime) yr, median(InstalledCapacity) ic
 from 'data/external/outages_2015-2024_clean.parquet' where EICCode is not null group by 1,2""")
g=c.sql("select unit,cc,name,q999 from capv").df()
p=c.sql("select pu,name,cc,cap,v0,v1 from inst where st='COMMISSIONED'").df()
pl=p.sort_values('v0').groupby('pu').last().reset_index()   # latest commissioned record per plant
norm=lambda s: re.sub(r'[^a-z0-9 ]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()).strip()
pl['n']=pl.name.map(norm); g['n']=g.name.map(norm)
# exact name match (gen unit reported under same name as production unit) -> 1:1 candidates
m=g.merge(pl[['pu','n','cc','cap']],on=['n','cc'],how='left')
print('exact name matches:',m.pu.notna().sum(),'of',len(g)); print(m[m.pu.notna()].groupby('cc').size())
m2=m[m.pu.notna()&(m.cap>0)].copy(); m2['ratio']=m2.q999/m2.cap
print(m2.ratio.describe().round(3))
m2[['unit','pu','cap']].rename(columns={'cap':'inst_cap'}).to_csv('cap_inst_match.csv',index=False)
c.execute("create or replace table capinst as select * from read_csv('cap_inst_match.csv')")
# curator comparison
d=c.sql("select k.unit,k.q999,k.q99,k.gmax,median(i.ic) ic from capv k join cur_ic i using(unit) group by all").df()
for v in ['q999','q99','gmax']:
  r=d[v]/d.ic; print(v,'vs curator IC: n',len(d),'median ratio %.3f  p10 %.3f p90 %.3f  |dev|>10%% share %.3f'%(r.median(),r.quantile(.1),r.quantile(.9),((r-1).abs()>0.1).mean()))
