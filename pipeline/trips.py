import duckdb
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
print(c.sql("describe av_expost").fetchall())
c.execute("""create table if not exists trips as
with g as (select g.unit, g.h, g.g, coalesce(m.mcap,k.q999) K, k.cc, k.ptype from gen_h g join capall k using(unit) left join mcap_uy m on m.unit=g.unit and m.yr=year(g.h)
  where k.ptype in ('Fossil Hard coal','Fossil Brown coal/Lignite','Nuclear') and year(g.h) between 2015 and 2025),
w as (select *, lag(g,2) over w gm2, lag(g,1) over w gm1, lead(g,1) over w g1, lead(g,2) over w g2, lead(g,3) over w g3,
   lag(h,1) over w hm1, lead(h,3) over w h3 from g window w as (partition by unit order by h))
select unit, cc, ptype, h, K from w
where gm2>=0.7*K and gm1>=0.7*K and g1<=0.05*K and g2<=0.05*K and g3<=0.05*K and hm1=h-interval 1 hour and h3=h+interval 3 hour""")
print(c.sql("select cc, count(*) from trips group by 1 order by 1").fetchall())
q="""select t.cc,
 count(*) n,
 round(avg((e.cap_min < 0.5*t.K)::int)*100,1) cov_ep,
 round(avg((e.any_forced and e.cap_min < 0.5*t.K)::int)*100,1) cov_ep_forced,
 round(avg((r1.cap_min < 0.5*t.K)::int)*100,1) cov_rt_h1,
 round(avg((r3.cap_min < 0.5*t.K)::int)*100,1) cov_rt_h3,
 round(avg((r24.cap_min < 0.5*t.K)::int)*100,1) cov_rt_h24
from trips t
left join av_expost e on e.unit=t.unit and e.h=t.h+interval 1 hour
left join av_rt r1 on r1.unit=t.unit and r1.h=t.h+interval 1 hour
left join av_rt r3 on r3.unit=t.unit and r3.h=t.h+interval 3 hour
left join av_rt r24 on r24.unit=t.unit and r24.h=t.h+interval 24 hour
group by rollup(t.cc) order by 1"""
d=c.sql(q).df(); print(d.to_string()); d.to_csv('T14_trips.csv',index=False)
print(c.sql(q.replace('t.cc','t.ptype').replace('group by rollup(t.ptype)','group by rollup(t.ptype)')).df().to_string())
