import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute("""create or replace table uy_mc as
with j as (select g.unit, year(g.h) yr, greatest(g.g,0) g, k.q999, coalesce(m.mcap, k.q999) cap, (m.mcap is not null) has_m,
  e.cap_min ex, r.cap_min rt, e.typ_min tex
 from gen_h g join capall k using(unit) left join mcap_uy m on m.unit=g.unit and m.yr=year(g.h)
 left join av_expost e on e.unit=g.unit and e.h=g.h left join av_rt r on r.unit=g.unit and r.h=g.h where g.g is not null),
a as (select *, least(cap, greatest(coalesce(ex,cap),0)) aex, least(cap, greatest(coalesce(rt,cap),0)) art from j)
select unit, yr, any_value(cap) cap, bool_and(has_m) has_m, count(*) h,
 sum(aex)/(any_value(cap)*count(*)) eaf_ex, sum(art)/(any_value(cap)*count(*)) eaf_rt, sum(least(g,1.2*cap))/(any_value(cap)*count(*)) cf,
 sum((g>0.01*cap)::int) h_run, sum((aex<0.05*cap)::int) h_out, sum((g<=0.01*cap and aex>=0.05*cap)::int) h_idle,
 sum((g>0.05*cap and aex<0.05*cap)::int) h_gio,
 sum(case when ex is null and rt is not null then cap-art else 0 end)/1e6 phantom_TWh,
 sum(case when rt is null and ex is not null then cap-aex else 0 end)/1e6 late_TWh
from a group by unit, yr""")
c.execute("copy (select u.*, k.cc, k.ptype from uy_mc u join capall k using(unit)) to 'data/derived/uy_mc.csv' (header)")
print('done', round(time.time()-t))
