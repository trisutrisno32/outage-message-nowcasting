import duckdb, time
c=duckdb.connect('data/derived/db.duckdb'); c.execute("SET memory_limit='4GB'; SET threads=2; SET temp_directory='tmp_duckdb'; SET preserve_insertion_order=false")
t=time.time()
# version validity windows (real-time knowledge): [pub_v, pub_{v+1})
c.execute("""create or replace table vwin as
 select ev, ver, pub, lead(pub) over (partition by ev order by ver) next_pub
 from (select ev, ver, min(pub) pub from outv where atype='GENERATION' group by 1,2)""")
def explode(name, where, s, e):
    c.execute(f"""create or replace table {name} as
    with iv as (
      select o.unit, o.typ, o.cap, {s} s, {e} e
      from outv o join vwin v using(ev,ver)
      where o.atype='GENERATION' and o.st='Active' and {where}),
    iv2 as (select *, date_trunc('hour', s) + case when s>date_trunc('hour',s) then interval 1 hour else interval 0 hour end hs from iv where e>s)
    select unit, h, min(cap) cap_min, bool_or(typ='Forced') any_forced,
           arg_min(typ, cap) typ_min
    from (select unit, typ, cap, unnest(generate_series(hs, e - interval 1 second, interval 1 hour)) h from iv2 where e > hs)
    group by 1,2""")
    print(name, c.execute(f"select count(*) from {name}").fetchall(), round(time.time()-t))
explode('av_expost', 'not o.old', 'o.ts0', 'o.ts1')
explode('av_rt', 'true', 'greatest(o.ts0, v.pub)', "least(o.ts1, coalesce(v.next_pub, timestamp '2100-01-01'))")
