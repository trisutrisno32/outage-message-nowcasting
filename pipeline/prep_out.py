import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute("""
create or replace table outv as
select distinct InstanceCode ev, Version::int ver, OldVersion='true' old, Status st, Type typ, AssetCode unit, AssetType atype,
  substr(AreaMapCode,1,2) cc, ProductionType ptype,
  "StartTimeSeries(UTC)"::timestamp ts0, "EndTimeSeries(UTC)"::timestamp ts1, "AvailableCapacity[MW]"::double cap,
  "VersionPublicationTimestamp(UTC)"::timestamp pub
from read_csv(['data/raw/outages.csv.gz','data/raw/out2024.csv.gz'], header=true, all_varchar=true, union_by_name=true)
""")
print('outv',time.time()-t)
print(c.sql("select cc, atype, count(distinct ev) events, count(distinct unit) units, count(*) rows from outv group by 1,2 order by 1,2"))
c.execute("""create or replace table inst as select distinct ProductionUnitCode pu, ProductionUnitName name, "ValidityPeriodStart(UTC)"::timestamp v0, "ValidityPeriodEnd(UTC)"::timestamp v1,
  Status st, ProductionType ptype, "InstalledCapacity[MW]"::double cap, substr(AreaMapCode,1,2) cc from read_csv('data/raw/installed.csv.gz',header=true,all_varchar=true)""")
print(c.sql("select cc,count(distinct pu) from inst group by 1"))
print('gen units matching outage GENERATION units:')
print(c.sql("""with g as (select distinct unit,cc from gen_h), o as (select distinct unit,cc from outv where atype='GENERATION'), p as (select distinct unit from outv where atype='PRODUCTION'), i as (select distinct pu from inst)
select g.cc, count(*) gen_units, count(o.unit) in_out_gen, count(p.unit) code_in_out_prod, count(i.pu) code_in_inst from g left join o using(unit) left join p using(unit) left join i on g.unit=i.pu group by 1 order by 1"""))
