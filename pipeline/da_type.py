import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
far="coalesce(v.next_pub, timestamp '2100-01-01')"
def cd(x): return f"date_trunc('day', {x} + interval 13 hour) + case when {x} + interval 13 hour > date_trunc('day', {x} + interval 13 hour) then interval 1 day else interval 0 day end"
def build(name, s, e, where):
    t=time.time()
    c.execute(f"""create or replace table {name} as
    with iv as (select o.unit, o.cap, (o.typ='Forced') f, (o.ev in (select ev from flag_ev)) stale, {s} s, {e} e from outv o join vwin v using(ev,ver)
       where o.atype='GENERATION' and o.st='Active' and {where}),
    iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
    select unit, h, min(case when f then cap end) cf, min(case when not f then cap end) cp, min(case when not f and not stale then cap end) cpn
    from (select unit, cap, f, stale, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs) group by 1,2""")
    print(name, round(time.time()-t), flush=True)
build('avt_da', f"greatest(o.ts0, {cd('v.pub')})", f"least(o.ts1, {cd(far)})", 'true')
build('avt_ep', "o.ts0", "o.ts1", 'not o.old')
c.execute("""create or replace table unav_t as
with k as (select a.unit, m.yr, a.cc, coalesce(m.mcap,a.q999) K from capall a join mcap_uy m using(unit)),
x as (select coalesce(e.unit,d.unit) unit, coalesce(e.h,d.h) h, e.cf ef, e.cp ep, d.cf df, d.cp dp, d.cpn dpn
  from avt_ep e full join avt_da d on d.unit=e.unit and d.h=e.h),
y as (select k.cc, x.h,
  k.K-least(k.K,greatest(coalesce(ef,k.K),0)) uef, k.K-least(k.K,greatest(coalesce(df,k.K),0)) udf,
  k.K-least(k.K,greatest(coalesce(ep,k.K),0)) uep, k.K-least(k.K,greatest(coalesce(dp,k.K),0)) udp,
  k.K-least(k.K,greatest(coalesce(dpn,k.K),0)) udpn
  from x join k on k.unit=x.unit and k.yr=year(x.h) where year(x.h) between 2015 and 2025)
select cc, h,
 sum(least(uef,udf))/1000 F_conf, sum(greatest(udf-uef,0))/1000 F_removed, sum(greatest(uef-udf,0))/1000 F_late,
 sum(least(uep,udp))/1000 P_conf, sum(greatest(udp-uep,0))/1000 P_removed, sum(greatest(uep-udp,0))/1000 P_late,
 sum(greatest(udpn-uep,0))/1000 P_removed_nostale
from y group by 1,2""")
print(c.sql("select cc, round(avg(F_conf),2) fc, round(avg(F_removed),2) fr, round(avg(F_late),2) fl, round(avg(P_conf),2) pc, round(avg(P_removed),2) pr, round(avg(P_late),2) pl, round(avg(P_removed_nostale),2) prn from unav_t group by 1 order by 1").df().to_string())
