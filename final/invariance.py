"""Truncated-data invariance test with the canonical label functions.

For each cutoff, version records are physically truncated (pub < cutoff) and generation records
are truncated at cutoff - LAG_H hours (assumed publication lag). Every component that depends on
publication time is recomputed from the truncated data and compared (a) with the same computation
on the full data and (b) with the stored values used to train the models.

Requires: chain database with tables V (versions: ev, ver, pub, st, s, e, unit) built by the
history notebook, the source DuckDB (outv), the analysis dataset E and the generation array G.
"""
import numpy as np, pandas as pd
from . import labels as L


def chain_tables(db, cut):
    db.execute(f"create or replace table Vt as select * from V where pub < timestamp '{cut}'").fetchall()
    db.execute("create or replace table Ft as select ev, unit, pub p1, s s1, e e1 from (select *, row_number() over (partition by ev order by pub, ver) rn from Vt) where rn=1").fetchall()
    db.execute("create or replace table Kt as select Vt.ev, Vt.ver, Vt.pub kap, Vt.s sk, Vt.e ek, Vt.unit, Ft.p1 p1e from Vt join Ft using(ev) where Vt.st in ('Cancelled','Withdrawn')").fetchall()
    db.execute("""create or replace table LINKt as select ev, ver, kap, evr, pr, kap+interval 2 hour lavail from (
     select *, row_number() over (partition by ev,ver order by epoch(least(er,ek)-greatest(sr,sk)) desc, abs(epoch(sr-sk))+abs(epoch(er-ek)), abs(epoch(pr-kap)), evr) rn from (
     with kb as (select Kt.*, cast(floor(epoch(kap)/7200) as bigint)+o.off b from Kt, (select unnest([-1,0,1]) off) o),
          fb as (select ev evr, unit, p1 pr, s1 sr, e1 er, cast(floor(epoch(p1)/7200) as bigint) b from Ft)
     select kb.ev, kb.ver, kb.kap, kb.sk, kb.ek, fb.evr, fb.pr, fb.sr, fb.er from kb join fb on fb.unit=kb.unit and fb.b=kb.b
     where fb.evr<>kb.ev and abs(epoch(fb.pr)-epoch(kb.kap))<=7200 and fb.pr>kb.p1e and fb.sr <= kb.ek + interval 1 hour and fb.er >= kb.sk - interval 1 hour)) where rn=1""").fetchall()


def chain_labels(db, E, idx):
    F_ = pd.DataFrame({'i': idx, 'cur': E.ev.values[idx], 'm': E.mC.values[idx].astype('datetime64[us]')})
    st = np.empty(len(E), object); ee = np.full(len(E), np.datetime64('NaT'), 'datetime64[us]')
    while len(F_):
        db.register('Fq', F_)
        R = db.execute("""with s as (select Fq.i, Fq.cur, Fq.m, Vt.ver, Vt.st, Vt.e, row_number() over (partition by Fq.i order by Vt.ver desc) rn
             from Fq join Vt on Vt.ev=Fq.cur and Vt.pub<=Fq.m)
             select s.i,s.cur,s.m,s.st,s.e,L.evr,L.lavail from s left join LINKt L on L.ev=s.cur and L.ver=s.ver where rn=1""").df()
        db.unregister('Fq')
        go = (R.st != 'Active') & R.evr.notna() & (R.lavail <= R.m)
        sp = R[~go]; st[sp.i.values] = sp.st.values; ee[sp.i.values] = sp.e.values.astype('datetime64[us]')
        F_ = R.loc[go, ['i', 'evr', 'm']].rename(columns={'evr': 'cur'})
    yE = ((st[idx] == 'Active') & (pd.to_datetime(ee[idx]) > E.e1.values[idx] + pd.Timedelta('1h'))).astype(int)
    yC = (st[idx] != 'Active').astype(int)
    return yE, yC


def run(db, con, E, G, uidx, cmax, Ku_unit, cut):
    """Return a dict of checks for one cutoff. E must be sorted by p1 (stable) with a RangeIndex."""
    cutT = pd.Timestamp(cut); out = {'cutoff': cut}
    gcut = int((cutT - pd.Timedelta(f'{L.LAG_H}h') - L.T0) / pd.Timedelta('1h'))
    p_ = (E.p1 < cutT).values; mO = (E.mO < cutT).values; mC = (E.mC < cutT).values
    # versions, links, chain labels
    chain_tables(db, cut)
    out['links_truncated'] = int(db.execute("select count(*) from LINKt").fetchall()[0][0])
    out['links_full_available_before_cut'] = int(db.execute(f"select count(*) from LINK where lavail < timestamp '{cut}'").fetchall()[0][0])
    out['links_identical'] = int(db.execute("select count(*) from LINKt t join LINK l using(ev,ver) where l.evr=t.evr").fetchall()[0][0])
    idx = np.where(mC)[0]; yE, yC = chain_labels(db, E, idx)
    out['chain_n'] = len(idx); out['chain_mismatch_vs_stored'] = int(((yE != E.y_ext5_m.values[idx]) | (yC != E.y_cxl5_m.values[idx])).sum())
    # as-of realized shares (truncated version data) for labels matured before cut
    S = E.loc[mO, ['ev', 'unit', 'hs2', 'he2', 'lost1', 'mcap', 'mO']].sort_values('unit')
    R = pd.concat([L.asof_realized_share(con, S.iloc[k:k + 25000], 'mcap', 'lost1', 'mO', cut=cut) for k in range(0, len(S), 25000)])
    M = E.loc[mO, ['ev', 'r_asof', 'y_over_asof']].merge(R, on='ev')
    out['asof_n'] = len(M); out['asof_share_maxabs_vs_stored'] = float(np.abs(M.r - M.r_asof).max())
    out['asof_label_mismatch_vs_stored'] = int(((M.r.clip(upper=1) < 0.5).astype(int) != M.y_over_asof).sum())
    # physical labels with generation truncated at cut - lag
    sub = E.loc[mO]; cm = cmax[mO]; Ku = sub.mcap.values
    full = L.physical_labels(sub, G, uidx, Ku, cm)['S']; trun = L.physical_labels(sub, G, uidx, Ku, cm, gen_cut_h=gcut)['S']
    out['physical_n'] = int(mO.sum()); out['physical_truncated_vs_full'] = int((full != trun).sum())
    out['physical_truncated_vs_stored'] = int((trun != sub.s_v3.values).sum())
    # dispatch proxy for messages published before cut
    subp = E.loc[p_]; Kp = subp.unit.map(Ku_unit).values
    r30t, rpt = L.dispatch_proxy(subp, G, uidx, Kp, gen_cut_h=gcut)
    st_ = subp.run30c.values
    out['dispatch_n'] = int(p_.sum()); out['dispatch_maxabs_vs_stored'] = float(np.nanmax(np.abs(r30t - st_)))
    out['dispatch_missing_mismatch'] = int((np.isnan(r30t) != np.isnan(st_)).sum())
    out['dispatch_runpre_mismatch'] = int(((rpt != subp.runprec.values) & ~(np.isnan(rpt) & np.isnan(subp.runprec.values))).sum())
    # history features from truncated-data labels (only labels matured before cut exist)
    Et = E.loc[p_].copy().reset_index(drop=True)
    Et = Et.merge(M[['ev', 'r']], on='ev', how='left'); Et['yO'] = (Et.r.clip(upper=1) < 0.5).astype(float)
    lab = pd.DataFrame({'ev': E.ev.values[idx], 'yE': yE, 'yC': yC}); Et = Et.merge(lab, on='ev', how='left')
    Et = Et.sort_values('p1', kind='stable').reset_index(drop=True)
    for col, labc, mcol, pr in [('h_over', 'yO', 'mO', 0.2), ('h_ext', 'yE', 'mC', 0.17), ('h_cxl', 'yC', 'mC', 0.24), ('h_nver', 'nvc', 'mC', 2.0)]:
        h = _hist_trunc(Et, labc, mcol, pr, cutT)
        out[f'{col}_maxabs_vs_stored'] = float(np.abs(h - Et[col].values).max())
    out['history_n'] = len(Et)
    return out


def _hist_trunc(Et, lab, mcol, prior, cutT, K=5):
    H = Et.loc[Et[mcol] < cutT, ['unit', mcol, lab]].rename(columns={mcol: 't'}).sort_values('t', kind='stable').copy(); H['one'] = 1.0
    G_ = H[['t', lab]].copy(); G_['gs'] = G_[lab].cumsum(); G_['gn'] = np.arange(1, len(G_) + 1)
    H['cn'] = H.groupby('unit').one.cumsum(); H['cs'] = H.groupby('unit')[lab].cumsum()
    x = pd.merge_asof(Et[['p1', 'unit']], H[['t', 'unit', 'cn', 'cs']].rename(columns={'t': 'p1'}), on='p1', by='unit', allow_exact_matches=False)
    gg = pd.merge_asof(Et[['p1']], G_[['t', 'gs', 'gn']].rename(columns={'t': 'p1'}), on='p1', allow_exact_matches=False)
    pri = np.where(gg.gn.fillna(0) >= 100, gg.gs / gg.gn.clip(lower=1), prior)
    return (x.cs.fillna(0).values + K * pri) / (x.cn.fillna(0).values + K)
