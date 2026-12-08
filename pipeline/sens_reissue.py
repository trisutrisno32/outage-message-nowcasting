import duckdb, time, sys
thr=int(sys.argv[1]) if len(sys.argv)>1 else 365
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute(f"""create or replace table flag_ev as
 with e as (select ev, max(ts1) end_ev from outv where atype='GENERATION' group by 1)
 select distinct o.ev from outv o join e using(ev) where o.atype='GENERATION' and o.pub > e.end_ev + interval {thr} day""")
print('flagged events', c.sql("select count(*) from flag_ev").fetchall(),
      c.sql("select cc, count(distinct ev) from outv where ev in (select ev from flag_ev) group by 1 order by 1").fetchall())
def explode(name, where, s, e):
    c.execute(f"""create or replace table {name} as
    with iv as (select o.unit, o.cap, {s} s, {e} e from outv o join vwin v using(ev,ver)
      where o.atype='GENERATION' and o.st='Active' and {where} and o.ev not in (select ev from flag_ev)),
    iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
    select unit, h, min(cap) cap_min from (select unit, cap, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs) group by 1,2""")
explode('avx_f','not o.old','o.ts0','o.ts1'); explode('avr_f','true','greatest(o.ts0, v.pub)',"least(o.ts1, coalesce(v.next_pub, timestamp '2100-01-01'))")
print('built', round(time.time()-t))
c.execute(f"""copy (with j as (select g.unit, year(g.h) yr, greatest(g.g,0) g, coalesce(m.mcap, k.q999) cap, e.cap_min ex, r.cap_min rt
 from gen_h g join capall k using(unit) left join mcap_uy m on m.unit=g.unit and m.yr=year(g.h)
 left join avx_f e on e.unit=g.unit and e.h=g.h left join avr_f r on r.unit=g.unit and r.h=g.h where g.g is not null),
a as (select *, least(cap, greatest(coalesce(ex,cap),0)) aex, least(cap, greatest(coalesce(rt,cap),0)) art from j)
select a.unit, yr, any_value(k.cc) cc, any_value(k.ptype) ptype, any_value(cap) cap, count(*) h,
 sum(aex)/(any_value(cap)*count(*)) eaf_ex, sum(art)/(any_value(cap)*count(*)) eaf_rt, sum(least(g,1.2*cap))/(any_value(cap)*count(*)) cf,
 sum(case when ex is null and rt is not null then cap-art else 0 end)/1e6 phantom_TWh,
 sum(case when rt is null and ex is not null then cap-aex else 0 end)/1e6 late_TWh
from a join capall k using(unit) group by a.unit, yr) to 'data/derived/uy_reissue_{thr}.csv' (header)""")
print('done', round(time.time()-t))
