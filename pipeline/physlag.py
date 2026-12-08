import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
# corrected coverage of abrupt shutdowns (NULL = no message)
print(c.sql("""select t.cc, count(*) n, round(avg(coalesce(e.cap_min < 0.5*t.K,false)::int)*100,1) cov_ep,
 round(avg(coalesce(e.any_forced and e.cap_min < 0.5*t.K,false)::int)*100,1) cov_forced
 from trips t left join av_expost e on e.unit=t.unit and e.h=t.h+interval 1 hour group by rollup(t.cc) order by 1""").df().to_string())
c.execute("""create or replace table fevents as
with f as (select ev, any_value(unit) unit, min(ts0) s, max(ts1) e, min(cap) cap from outv where atype='GENERATION' and not old and st='Active' and typ='Forced' group by 1),
p as (select ev, min(pub) p1 from outv where atype='GENERATION' group by 1)
select f.*, p.p1, k.cc, k.ptype, coalesce(m.mcap,k.q999) K from f join p using(ev) join capall k using(unit) left join mcap_uy m on m.unit=f.unit and m.yr=year(f.s)
where k.ptype in ('Fossil Hard coal','Fossil Brown coal/Lignite','Nuclear','Fossil Gas') and year(f.s) between 2015 and 2025
  and f.e - f.s >= interval 6 hour""")
c.execute("""create or replace table fphys as
with x as (select f.ev, f.cc, f.ptype, f.s, f.p1, f.K, f.cap, date_trunc('hour', f.s) hs from fevents f where f.cap <= 0.05*f.K),
pre as (select x.*, g.g gpre from x join gen_h g on g.unit=(select unit from fevents where ev=x.ev) and g.h = x.hs - interval 2 hour)
select * from pre""")
