import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
c.execute("""create or replace table fphys as
with x as (select ev, unit, cc, ptype, s, p1, K, date_trunc('hour', s) hs from fevents where cap <= 0.05*K),
pre as (select x.* from x join gen_h g on g.unit=x.unit and g.h = x.hs - interval 2 hour where g.g >= 0.5*x.K),
d as (select pre.ev, min(g.h) dh from pre join gen_h g on g.unit=pre.unit and g.h between pre.hs - interval 3 hour and pre.hs + interval 6 hour
      where g.g <= 0.05*pre.K group by 1)
select pre.*, d.dh from pre left join d using(ev)""")
q="""select cc, count(*) n, round(avg((dh is not null)::int)*100,1) pct_drop_found,
 round(quantile_cont(epoch(s - dh)/3600, 0.5),2) med_start_minus_drop_h,
 round(avg((abs(epoch(s - dh)/3600) <= 1.5)::int)*100,1) pct_start_within_1h,
 round(quantile_cont(epoch(p1 - dh)/3600, 0.5),2) med_pub_minus_drop_h,
 round(quantile_cont(epoch(p1 - dh)/3600, 0.9),1) p90_pub_minus_drop_h,
 round(avg((p1 > dh + interval 2 hour)::int)*100,1) pct_pub_gt1h_after,
 round(avg((p1 > dh + interval 25 hour)::int)*100,1) pct_pub_gt1d_after,
 round(avg((p1 < dh - interval 1 hour)::int)*100,1) pct_pub_before_drop
from fphys where dh is not null group by rollup(cc) order by 1"""
d=c.sql(q).df(); print(d.to_string()); d.to_csv('T15_physlag.csv',index=False)
print(c.sql("select count(*), sum((dh is null)::int) from fphys").fetchall())
