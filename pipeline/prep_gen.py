import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute("""
create or replace table gen_h as
select GenerationUnitCode unit,
       substr(AreaMapCode,1,2) cc,
       any_value(GenerationUnitName) name, any_value(GenerationUnitType) ptype,
       date_trunc('hour', "DateTime(UTC)"::timestamp) h,
       avg("ActualGenerationOutput[MW]"::double) g
from (
  select distinct GenerationUnitCode, AreaMapCode, GenerationUnitName, GenerationUnitType, "DateTime(UTC)", "ActualGenerationOutput[MW]"
  from read_csv(['data/raw/gen1.csv.gz','data/raw/gen2.csv.gz'], header=true, all_varchar=true, delim=',', quote='"')
)
group by 1,2,5
""")
print('gen_h built',time.time()-t)
print(c.sql("select cc, count(distinct unit) units, count(*) rows, min(h), max(h) from gen_h group by 1 order by 1"))
print(c.sql("select count(*) from (select unit,h,count(*) k from gen_h group by 1,2 having k>1)"))
