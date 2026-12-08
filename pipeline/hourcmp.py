import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
print(c.sql("describe select * from 'data/external/outages_2015-2024_clean.parquet'").fetchall()[:20])
c.execute("""create or replace temp table cur as select DateTime h, EICCode unit, InstalledCapacity ic,
  AvailableCapacity_entsoe_ex_post a1, AvailableCapacity_entsoe_real_time a2
  from 'data/external/outages_2015-2024_clean.parquet' where year(DateTime) in (2021,2023)""")
q="""with j as (select c.*, e.cap_min ex, r.cap_min rt from cur c left join av_expost e using(unit,h) left join av_rt r using(unit,h)
 where c.unit in (select distinct unit from gen_h))
select year(h) yr, count(*) n,
 round(avg((a1<ic-0.5)::int),4) cur_unav, round(avg((ex is not null and ex<ic-0.5)::int),4) our_unav,
 round(avg(((a1<ic-0.5) <> coalesce(ex<ic-0.5,false))::int),4) disagree_ex,
 round(avg(((a2<ic-0.5) <> coalesce(rt<ic-0.5,false))::int),4) disagree_rt,
 round(avg(case when a1<ic-0.5 and ex<ic-0.5 then abs(a1-ex)/ic end),4) mean_absdiff_both,
 round(avg(((a1<ic-0.5) and ex is null)::int),4) cur_only, round(avg(((a1>=ic-0.5) and ex<ic-0.5)::int),4) ours_only
from j group by 1"""
print(c.sql(q))
