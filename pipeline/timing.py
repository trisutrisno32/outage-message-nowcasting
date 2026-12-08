import duckdb, pandas as pd
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'")
u=pd.read_csv('uy4.csv'); u=u[u.h>=8000]
u['t']=(u.eaf_rt-u.eaf_ex)*100
print('timing pp: mean %.2f  |t|>1pp %.3f  |t|>5pp %.3f  rt>ex share %.3f  rt<ex share %.3f'%(u.t.mean(),(u.t.abs()>1).mean(),(u.t.abs()>5).mean(),(u.t>0.5).mean(),(u.t<-0.5).mean()))
print(u.groupby('cc').t.agg(['mean','median',lambda s:(s.abs()>1).mean(),lambda s:(s.abs()>5).mean()]).round(3))
# publication lag: how late is the first version published relative to outage start (forced vs planned)
print(c.sql("""with f as (select ev, any_value(typ) typ, min(ts0) start, min(pub) firstpub, any_value(cc) cc from outv where atype='GENERATION' and ver=1 group by ev)
select cc, typ, count(*) n, round(quantile_cont(epoch(firstpub-start)/3600,0.5),2) med_lag_h, round(avg((firstpub>start)::int),3) share_published_after_start,
 round(avg((firstpub>start+interval 1 hour)::int),3) share_gt1h, round(avg((firstpub>start+interval 1 day)::int),3) share_gt1d
from f group by 1,2 order by 1,2"""))
# hours: how many ex-post outage unit-hours were unknown in real time
print(c.sql("""select count(*) expost_h, sum((r.unit is null)::int) unknown_rt, round(avg((r.unit is null)::int),4) share_unknown
 from av_expost e left join av_rt r using(unit,h)"""))
print(c.sql("""select count(*) rt_h, sum((e.unit is null)::int) not_in_expost, round(avg((e.unit is null)::int),4) share
 from av_rt r left join av_expost e using(unit,h)"""))
