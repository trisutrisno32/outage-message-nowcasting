import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
c.execute("create or replace temp table cu as select unit, cap from capu where cap>=10")
q="""with e as (select e.unit,e.h,e.cap_min ex from av_expost e join cu using(unit)),
r as (select r.unit,r.h,r.cap_min rt, r.typ_min typ from av_rt r join cu using(unit)),
j as (select coalesce(e.unit,r.unit) unit, coalesce(e.h,r.h) h, ex, rt, typ from e full join r using(unit,h))
select substr(o.cc,1,2) cc, year(j.h) yr,
 sum((ex is null)::int) phantom_h, sum((rt is null)::int) late_h, sum((ex is not null and rt is not null)::int) both_h,
 round(sum(case when ex is null then k.cap-rt else 0 end)/1e6,3) phantom_TWh,
 round(sum(case when rt is null then k.cap-ex else 0 end)/1e6,3) late_TWh,
 round(sum(case when ex is not null and rt is not null then rt-ex else 0 end)/1e6,3) cap_rev_TWh
from j join cu k using(unit) join (select unit, any_value(cc) cc from gen_h group by 1) o using(unit)
group by 1,2 order by 1,2"""
d=c.sql(q).df(); d.to_csv('T4_mechanism.csv',index=False)
print(d.groupby('cc')[['phantom_h','late_h','both_h','phantom_TWh','late_TWh','cap_rev_TWh']].sum())
print(d[d.cc=='PL'].to_string())
print(c.sql("""select cc, st, count(distinct ev) n from outv where not old group by 1,2 order by 1,2"""))
