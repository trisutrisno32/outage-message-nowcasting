import os, duckdb, numpy as np, pandas as pd
C=os.environ['CS_WORKDIR']+'/.cache'; os.makedirs('v3',exist_ok=True)
E=pd.read_parquet(f'{C}/v3_dataset.parquet',columns=['ev','unit','cc','typ1','p1','hs2','he2','lost1','mcap','p_T1c','r_asof','mO'])
E['p1']=pd.to_datetime(E.p1); T0=pd.Timestamp('2015-01-01')
um=pd.read_parquet(f'{C}/umap.parquet'); uidx=dict(zip(um.unit,um.ui)); U=np.load(f'{C}/U.npy',mmap_mode='r')
units=pd.DataFrame({'unit':E.unit.unique()}); units['ui']=units.unit.map(uidx); ucc=E.groupby('unit').cc.first().astype(str)
units['cc']=units.unit.map(ucc); units['K']=units.unit.map(E.groupby('unit').mcap.first())
db=duckdb.connect(); db.execute("set memory_limit='2GB'; set threads=2")
db.execute("attach 'data/derived/db.duckdb' as src (read_only)")
db.register('UN',units[['unit']]); db.execute("create table O as select o.* from src.outv o join UN using(unit)")
db.execute("create table VV as select ev, ver, min(pub) pub from O group by ev, ver")
# first-version message records (sample) as hour ranges
tr=(E.p1<'2022-01-01')&(pd.to_datetime(E.mO)<'2022-01-01')
clim=E[tr].groupby(['cc','typ1'],observed=True).r_asof.apply(lambda s:s.clip(upper=3).mean())
E['clim']=np.asarray(E.set_index(['cc','typ1']).index.map(clim),dtype=float)
E['a']=((pd.to_datetime(E.hs2)-T0)/pd.Timedelta('1h')).astype(int); E['b']=((pd.to_datetime(E.he2)-T0)/pd.Timedelta('1h')).astype(int)
E['p1h']=((E.p1-T0)/pd.Timedelta('1h')).values
# per-event latest-version status as of origin is needed to drop cancelled messages (P3)
def origin_frame(o):
    oh=int((o-T0)/pd.Timedelta('1h')); H=np.arange(oh+1,oh+169)
    # B2: latest version as of o for events overlapping horizon
    q=f"""with ce as (select distinct ev from O where pub<=timestamp '{o}' and ts1 > timestamp '{o}' and ts0 < timestamp '{o}' + interval 169 hour),
      lv as (select VV.ev, max(VV.ver) ver from VV join ce using(ev) where VV.pub<=timestamp '{o}' group by VV.ev)
      select O.ev, O.unit, O.st, date_trunc('hour', O.ts0 + interval 3599999 millisecond) c0, date_trunc('hour', O.ts1 + interval 3599999 millisecond) c1, O.cap
      from O join lv on O.ev=lv.ev and O.ver=lv.ver"""
    L=db.execute(q).df()
    act=L[L.st=='Active']; acts=set(L.ev[L.st=='Active'])
    rows={}
    def add(key,u,h0,h1,val,agg):
        pass
    res=[]
    for kind,frame in [('B2',act)]:
        for r in frame.itertuples():
            h0=max(int((r.c0-T0)/pd.Timedelta('1h')),oh+1); h1=min(int((r.c1-T0)/pd.Timedelta('1h')),oh+169)
            if h1>h0: res.append((r.unit,h0,h1,r.cap))
    B2=pd.DataFrame(res,columns=['unit','h0','h1','cap'])
    # first-version sample messages published <= o
    S=E[(E.p1h<=oh)&(E.b>oh+1)&(E.a<oh+169)]
    still=S.ev.isin(acts)|~S.ev.isin(set(L.ev))  # active at o, or not overlapping-check (keep)
    cancelled=S.ev.isin(set(L.ev[L.st!='Active']))
    out=[]
    for u_,ui,cc,K in units[['unit','ui','cc','K']].itertuples(index=False):
        y=np.asarray(U[ui,oh+1:oh+169],dtype=float)
        b2=np.full(168,K); 
        for r in B2[B2.unit==u_].itertuples(): b2[r.h0-oh-1:r.h1-oh-1]=np.minimum(b2[r.h0-oh-1:r.h1-oh-1],r.cap)
        b2=np.clip(K-b2,0,None)
        Su=S[S.unit==u_]; b1=np.zeros(168); p1_=np.zeros(168); p3=np.zeros(168); clm=np.zeros(168)
        for r in Su.itertuples():
            lo,hi=max(r.a,oh+1)-oh-1,min(r.b,oh+169)-oh-1
            if hi<=lo: continue
            b1[lo:hi]=np.maximum(b1[lo:hi],r.lost1); p1_[lo:hi]=np.maximum(p1_[lo:hi],r.lost1*r.p_T1c); clm[lo:hi]=np.maximum(clm[lo:hi],r.lost1*r.clim)
            if r.ev not in cancelled_set: p3[lo:hi]=np.maximum(p3[lo:hi],r.lost1*r.p_T1c)
        out.append(pd.DataFrame({'cc':cc,'hz':np.arange(1,169),'y':y,'B1':b1,'B2':b2,'P1':p1_,'P3':p3,'Clim':clm}))
    return out
