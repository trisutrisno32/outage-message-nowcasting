import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
c.execute("""create or replace table mgu as select distinct GenerationUnitCode unit, GenerationUnitName gname, ProductionUnitCode pu, GenerationUnitStatus st,
  substr(AreaMapCode,1,2) cc, "ValidityPeriodStart(UTC)"::timestamp v0, coalesce(try_cast(nullif("ValidityPeriodEnd(UTC)",'') as timestamp), timestamp '2030-01-01') v1,
  try_cast("GenerationUnitInstalledCapacity[MW]" as double) gcap
 from read_csv('data/raw/master_units.csv.gz', header=true, all_varchar=true)""")
print(c.sql("select cc, st, count(distinct unit) from mgu group by 1,2 order by 1,2").fetchall())
# capacity per unit-year: overlap-weighted mean over records with gcap>0 (any status), years 2015-2025
c.execute("""create or replace table mcap_uy as
with y as (select unnest(range(2015,2026)) yr),
o as (select m.unit, y.yr, m.gcap,
   epoch(least(m.v1, make_timestamp(y.yr+1,1,1,0,0,0)) - greatest(m.v0, make_timestamp(y.yr,1,1,0,0,0))) w
 from mgu m, y where m.gcap>0 and m.v0 < make_timestamp(y.yr+1,1,1,0,0,0) and m.v1 > make_timestamp(y.yr,1,1,0,0,0))
select unit, yr, sum(gcap*w)/sum(w) mcap, max(gcap) mcap_max from o where w>0 group by 1,2""")
c.execute("create or replace table mcap_u as select unit, median(mcap) mcap from mcap_uy group by 1")
print(c.sql("""select k.cc, count(*) units, count(m.unit) matched, round(median(k.q999/m.mcap),3) med_ratio,
  round(quantile_cont(k.q999/m.mcap,0.1),3) p10, round(quantile_cont(k.q999/m.mcap,0.9),3) p90, round(avg((abs(k.q999/m.mcap-1)>0.1)::int),3) dev10
 from capv k left join mcap_u m using(unit) where k.q999>=10 group by 1 order by 1"""))
# vs curator IC for DE
print(c.sql("""select count(*), round(median(m.mcap/i.ic),3), round(avg((abs(m.mcap/i.ic-1)>0.05)::int),3) from mcap_u m join (select unit, median(ic) ic from cur_ic group by 1) i using(unit)"""))
