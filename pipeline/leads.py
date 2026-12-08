import duckdb, time, sys
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
def build(tag, s, e):
    t=time.time()
    c.execute(f"""create or replace table avL_{tag} as
    with iv as (select o.unit, o.cap, {s} s, {e} e from outv o join vwin v using(ev,ver) where o.atype='GENERATION' and o.st='Active'),
    iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
    select unit, h, min(cap) cap_min from (select unit, cap, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs) group by 1,2""")
    c.execute(f"""create or replace table uyL_{tag} as
    with j as (select g.unit, year(g.h) yr, coalesce(m.mcap, k.q999) cap, e.cap_min ex, r.cap_min rt
      from gen_h g join capall k using(unit) left join mcap_uy m on m.unit=g.unit and m.yr=year(g.h)
      left join av_expost e on e.unit=g.unit and e.h=g.h left join avL_{tag} r on r.unit=g.unit and r.h=g.h where g.g is not null),
    a as (select *, least(cap, greatest(coalesce(ex,cap),0)) aex, least(cap, greatest(coalesce(rt,cap),0)) art from j)
    select unit, yr, any_value(cap) cap, count(*) h, sum(aex)/(any_value(cap)*count(*)) eaf_ex, sum(art)/(any_value(cap)*count(*)) eaf_L,
      sum(case when ex is null and rt is not null then cap-art else 0 end)/1e6 removed_TWh,
      sum(case when rt is null and ex is not null then cap-aex else 0 end)/1e6 late_TWh,
      sum(abs(art-aex))/1e6 absdiff_TWh
    from a group by 1,2""")
    c.execute(f"drop table avL_{tag}")
    print(tag, round(time.time()-t), flush=True)
far="coalesce(v.next_pub, timestamp '2100-01-01')"
for L in [1,6,24,168]:
    build(f'h{L}', f"greatest(o.ts0, v.pub + interval {L} hour)", f"least(o.ts1, {far} + interval {L} hour)")
# day-ahead gate: belief at D-1 11:00 UTC for all hours of UTC day D
build('da', "greatest(o.ts0, date_trunc('day', v.pub + interval 13 hour) + case when v.pub + interval 13 hour > date_trunc('day', v.pub + interval 13 hour) then interval 1 day else interval 0 day end)",
      f"least(o.ts1, date_trunc('day', {far} + interval 13 hour) + case when {far} + interval 13 hour > date_trunc('day', {far} + interval 13 hour) then interval 1 day else interval 0 day end)")
