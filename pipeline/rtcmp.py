import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
c.execute("""create or replace table cur23 as select DateTime h, EICCode unit, InstalledCapacity ic,
  AvailableCapacity_entsoe_ex_post a1, AvailableCapacity_entsoe_real_time a2, Event_entsoe_real_time ev2, Event_entsoe_ex_post ev1
  from 'data/external/outages_2015-2024_clean.parquet' where year(DateTime)=2023""")
print(c.sql("""with j as (select c.*, e.cap_min ex, r.cap_min rt from cur23 c left join av_expost e using(unit,h) left join av_rt r using(unit,h) where c.unit in (select unit from gen_h group by 1))
select (a2<ic-0.5) cur_rt, (rt<ic-0.5) is true our_rt, (a1<ic-0.5) cur_ex, count(*) n from j group by all order by n desc"""))
# sample: cur rt unavailable, ours not
print(c.sql("""with j as (select c.*, r.cap_min rt from cur23 c left join av_rt r using(unit,h) where c.unit in (select unit from gen_h group by 1))
select unit,h,ic,a1,a2,rt,ev2,ev1 from j where a2<ic-0.5 and rt is null using sample 6 rows (reservoir, 7)""").df().to_string())
print(c.sql("""with j as (select c.*, r.cap_min rt from cur23 c left join av_rt r using(unit,h) where c.unit in (select unit from gen_h group by 1))
select unit,h,ic,a1,a2,rt,ev2,ev1 from j where a2>=ic-0.5 and rt<ic-0.5 using sample 6 rows (reservoir, 7)""").df().to_string())
