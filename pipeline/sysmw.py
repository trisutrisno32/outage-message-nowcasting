import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
q="""with k as (select a.unit, a.cc, coalesce(m.mcap,a.q999) cap, m.yr from capall a left join mcap_uy m using(unit)),
x as (select coalesce(e.unit,r.unit) unit, coalesce(e.h,r.h) h, e.cap_min ex, r.cap_min rt from av_expost e full join av_rt r using(unit,h)),
y as (select k.cc, x.h, sum(least(k.cap,greatest(coalesce(x.ex,k.cap),0)) - least(k.cap,greatest(coalesce(x.rt,k.cap),0))) d_mw
  from x join k on k.unit=x.unit and k.yr=year(x.h) where year(x.h) between 2015 and 2025 group by 1,2)
select cc, count(*) hours_nonzero, round(quantile_cont(d_mw,0.5)) p50, round(quantile_cont(d_mw,0.95)) p95, round(quantile_cont(d_mw,0.99)) p99, round(max(d_mw)) mx,
 sum((d_mw>1000)::int) h_gt1GW, sum((d_mw< -1000)::int) h_lt_m1GW from y group by 1 order by 1"""
print(c.sql(q).df().to_string())
