import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
far="coalesce(v.next_pub, timestamp '2100-01-01')"
def cd(x): return f"date_trunc('day', {x} + interval 13 hour) + case when {x} + interval 13 hour > date_trunc('day', {x} + interval 13 hour) then interval 1 day else interval 0 day end"
def build(name, extra):
    t=time.time()
    c.execute(f"""create or replace table {name} as
    with iv as (select o.unit, o.cap, greatest(o.ts0, {cd('v.pub')}) s, least(o.ts1, {cd(far)}) e from outv o join vwin v using(ev,ver)
       where o.atype='GENERATION' and o.st='Active' {extra}),
    iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
    select unit, h, min(cap) cap_min from (select unit, cap, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs) group by 1,2""")
    print(name, round(time.time()-t), flush=True)
build('av_da','')
build('av_daf','and o.ev not in (select ev from flag_ev)')
t=time.time()
c.execute("""create or replace table unav_ch as
with k as (select a.unit, a.cc, m.yr, coalesce(m.mcap, a.q999) K from capall a join mcap_uy m using(unit)),
x as (select coalesce(e.unit, d.unit, f.unit) unit, coalesce(e.h, d.h, f.h) h, e.cap_min ep, d.cap_min da, f.cap_min daf
  from av_expost e full join av_da d on d.unit=e.unit and d.h=e.h full join av_daf f on f.unit=coalesce(e.unit,d.unit) and f.h=coalesce(e.h,d.h)),
y as (select k.cc, x.h, k.K - least(k.K, greatest(coalesce(x.ep,k.K),0)) u_ep, k.K - least(k.K, greatest(coalesce(x.da,k.K),0)) u_da,
   k.K - least(k.K, greatest(coalesce(x.daf,k.K),0)) u_daf from x join k on k.unit=x.unit and k.yr=year(x.h) where year(x.h) between 2015 and 2025)
select cc, h, sum(u_ep)/1000 U_ep, sum(u_da)/1000 U_da, sum(least(u_ep,u_da))/1000 U_conf,
  sum(greatest(u_da-u_ep,0))/1000 U_removed, sum(greatest(u_ep-u_da,0))/1000 U_late,
  sum(greatest(u_daf-u_ep,0))/1000 U_removed_nostale from y group by 1,2""")
print('unav_ch', round(time.time()-t))
print(c.sql("select cc, round(avg(U_ep),2) ep, round(avg(U_da),2) da, round(avg(U_conf),2) conf, round(avg(U_removed),2) rem, round(avg(U_late),2) late, round(avg(U_removed_nostale),2) rem_ns, count(*) n from unav_ch group by 1 order by 1").df().to_string())
