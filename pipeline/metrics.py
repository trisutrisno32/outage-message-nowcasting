import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute("""create or replace table capu as select unit, any_value(cc) cc, any_value(ptype) ptype, any_value(name) name,
   quantile_cont(g, 0.999) cap, count(*) nh from gen_h where g>0 group by 1""")
c.execute("""create or replace table uy4 as
with j as (
 select g.unit, g.cc, k.ptype, year(g.h) yr, k.cap, greatest(g.g,0) g,
   least(k.cap, greatest(coalesce(e.cap_min, k.cap),0)) a_ex,
   least(k.cap, greatest(coalesce(r.cap_min, k.cap),0)) a_rt,
   coalesce(e.any_forced,false) f_ex, coalesce(r.any_forced,false) f_rt,
   e.typ_min t_ex, r.typ_min t_rt
 from gen_h g join capu k using(unit)
 left join av_expost e on e.unit=g.unit and e.h=g.h
 left join av_rt r on r.unit=g.unit and r.h=g.h
 where g.g is not null and k.cap>=10)
select unit, any_value(cc) cc, any_value(ptype) ptype, yr, any_value(cap) cap, count(*) h,
  sum(a_ex)/(any_value(cap)*count(*)) eaf_ex, sum(a_rt)/(any_value(cap)*count(*)) eaf_rt, sum(g)/(any_value(cap)*count(*)) cf,
  sum((g>0.01*cap)::int) h_run,
  sum((a_ex<0.05*cap)::int) h_out_ex, sum((a_rt<0.05*cap)::int) h_out_rt,
  sum((a_ex<0.05*cap and t_ex='Forced')::int) h_fout_ex, sum((a_rt<0.05*cap and t_rt='Forced')::int) h_fout_rt,
  sum((g<=0.01*cap and a_ex>=0.05*cap)::int) h_idle_ex,
  sum((g>0.05*cap and a_ex<0.05*cap)::int) h_gen_in_out_ex,
  sum((g>0.05*cap and a_rt<0.05*cap)::int) h_gen_in_out_rt
from j group by unit, yr""")
c.execute("copy uy4 to 'data/derived/uy4.csv' (header)")
print('done',round(time.time()-t)); print(c.sql("select cc,count(*),count(distinct unit) from uy4 group by 1 order by 1"))
