import duckdb, pandas as pd
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
c.execute("""create or replace table evclass as
with f as (select ev, any_value(typ) typ, min(ts0) s from outv where atype='GENERATION' and not old and st='Active' group by 1),
p as (select ev, min(pub) p1 from outv where atype='GENERATION' group by 1)
select f.ev, f.typ, (p.p1 >= f.s - interval 1 hour) unpl_t from f join p using(ev)""")
print(c.sql("""select o.cc, e.typ, e.unpl_t, count(*) n from evclass e join (select ev, any_value(cc) cc from outv where atype='GENERATION' group by 1) o using(ev) group by all order by all""").df().pivot_table(index=['cc','typ'],columns='unpl_t',values='n').to_string())
c.execute("""create or replace table av_cls as
with iv as (select o.unit, o.cap, o.ts0 s, o.ts1 e, (o.typ='Forced') lab_f, x.unpl_t from outv o join evclass x using(ev)
  where o.atype='GENERATION' and not o.old and o.st='Active'),
iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
select unit, h, min(case when lab_f then cap end) cap_lab, min(case when unpl_t then cap end) cap_tim
from (select unit, cap, lab_f, unpl_t, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs and (lab_f or unpl_t)) group by 1,2""")
c.execute("""create or replace table uy_cls as
with j as (select g.unit, year(g.h) yr, coalesce(m.mcap,k.q999) cap, a.cap_lab, a.cap_tim from gen_h g join capall k using(unit)
  left join mcap_uy m on m.unit=g.unit and m.yr=year(g.h) left join av_cls a on a.unit=g.unit and a.h=g.h where g.g is not null)
select unit, yr, any_value(cap) cap, count(*) h,
 sum(cap - least(cap, greatest(coalesce(cap_lab,cap),0)))/(any_value(cap)*count(*)) fuf_lab,
 sum(cap - least(cap, greatest(coalesce(cap_tim,cap),0)))/(any_value(cap)*count(*)) fuf_tim from j group by 1,2""")
u=c.sql("select u.*, k.cc, k.ptype from uy_cls u join capall k using(unit)").df()
b=pd.read_csv('uy_mc_final.csv'); b=b[b.h>=7000]; u=u.merge(b[['unit','yr']],on=['unit','yr'])
th={'Fossil Hard coal','Fossil Brown coal/Lignite','Fossil Gas','Nuclear','Fossil Oil','Fossil Coal-derived gas'}
t=u[u.ptype.isin(th)]
S=t.groupby('cc').apply(lambda d: pd.Series({'uy':len(d),'FUF_label':(d.fuf_lab*d.cap).sum()/d.cap.sum()*100,'FUF_timing':(d.fuf_tim*d.cap).sum()/d.cap.sum()*100})).round(2)
print(S); S.to_csv('T16_fuf.csv')
f2=t.assign(f=t.ptype.map({'Fossil Hard coal':'Coal','Fossil Brown coal/Lignite':'Lignite','Fossil Gas':'Gas','Fossil Coal-derived gas':'Gas','Nuclear':'Nuclear','Fossil Oil':'Oil'}))
F=f2.groupby(['cc','f']).apply(lambda d: pd.Series({'uy':len(d),'lab':(d.fuf_lab*d.cap).sum()/d.cap.sum()*100,'tim':(d.fuf_tim*d.cap).sum()/d.cap.sum()*100})).round(2)
print(F[F.uy>=20]); F.to_csv('T17_fuf_fuel.csv')
