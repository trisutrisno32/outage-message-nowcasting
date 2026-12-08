import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
print(c.sql("""select st, old, typ, count(*) n, round(sum(epoch(ts1-ts0))/3600/1e6,2) Mhours from outv where atype='GENERATION' group by 1,2,3 order by 1,2,3"""))
print(c.sql("""select count(*) from outv where atype='GENERATION' and (ts1<=ts0 or pub is null or ts0 < '2014-01-01' or ts1 > '2030-01-01')"""))
print(c.sql("""select quantile_cont(epoch(ts1-ts0)/3600,[0.5,0.9,0.99,1.0]) from outv where atype='GENERATION' and not old and st='Active'"""))
