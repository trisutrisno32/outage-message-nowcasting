import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
c.execute("""create or replace table capall as
 select k.unit, k.cc, k.ptype, k.q999, k.q99, k.gmax,
   coalesce(ci.ic, mi.inst_cap, k.q999) cinst, (ci.ic is not null or mi.inst_cap is not null) has_inst
 from capv k left join (select unit, median(ic) ic from cur_ic group by 1) ci using(unit)
 left join capinst mi using(unit) where k.q999>=10""")
print(c.sql("select cc, count(*), sum(has_inst::int) from capall group by 1 order by 1").fetchall())
A=lambda cap,col: f"least({cap}, greatest(coalesce({col}, {cap}),0))"
vs=['q999','q99','gmax','cinst']
sel=[]
for v in vs:
  sel+= [f"sum({A('k.'+v,'e.cap_min')})/(any_value(k.{v})*count(*)) eaf_ex_{v}",
         f"sum({A('k.'+v,'r.cap_min')})/(any_value(k.{v})*count(*)) eaf_rt_{v}",
         f"sum(least(g.g,k.{v}*1.2))/(any_value(k.{v})*count(*)) cf_{v}"]
aex=A('k.q999','e.cap_min')
for o in [1,5,10,50]:
  sel.append(f"sum(({aex}<{o/100}*k.q999)::int) out_o{o}")
  for r in [0.5,1,5,10]:
    rn=str(r).replace('.','p')
    sel.append(f"sum((g.g<={r/100}*k.q999 and {aex}>={o/100}*k.q999)::int) idle_o{o}_r{rn}")
for r in [0.5,1,5,10]:
  rn=str(r).replace('.','p'); sel.append(f"sum((g.g>{r/100}*k.q999)::int) run_r{rn}")
for o in [1,5,10,50]:
  sel.append(f"sum((g.g>0.05*k.q999 and {aex}<{o/100}*k.q999)::int) gio_o{o}")
q=f"""create or replace table sens_uy as
select g.unit, any_value(k.cc) cc, any_value(k.ptype) ptype, year(g.h) yr, any_value(k.q999) cap, any_value(k.has_inst) has_inst, count(*) h, {', '.join(sel)}
from (select unit,h,greatest(g,0) g from gen_h where g is not null) g join capall k using(unit)
left join av_expost e on e.unit=g.unit and e.h=g.h left join av_rt r on r.unit=g.unit and r.h=g.h
group by g.unit, year(g.h)"""
c.execute(q); c.execute("copy sens_uy to 'data/derived/sens_uy.csv' (header)")
print('done',round(time.time()-t))
