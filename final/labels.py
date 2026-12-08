"""Canonical label and feature functions used by the final analysis.

Every label and capacity-dependent quantity in the article is computed here, once, so that the
main dataset, model training, the historical-capacity sensitivity analysis and the truncated-data
invariance test all use the same definitions.

Conventions
-----------
* Hours are indexed from T0 = 2015-01-01 00:00 UTC (index 0) on the unit-hour generation array G
  (rows = units, columns = hours; NaN = no published generation value).
* The evaluation window of message i is [hs2, he2): hs2 = ceil-to-hour(max(start, first publication)),
  he2 = min(ceil-to-hour(announced end), hs2 + 168 h).
* K is the installed capacity used for the margin and the dispatch threshold. In the main analysis
  K = K_u (constant median of yearly master-data capacity); in the historical-capacity sensitivity
  K = K_hist (capacity of the year before publication, earliest available year as fallback).
* c_max is the largest remaining available capacity announced in the earliest published version
  (order: publication time, then version number). It does not depend on K.
"""
import numpy as np
import pandas as pd

T0 = pd.Timestamp("2015-01-01")
DELTA = 0.05      # margin as a share of K
ALPHA = 0.5       # share of window hours with generation above c_max + DELTA*K
MIN_OBS = 6       # minimum observed generation hours in the window (G_i >= 6)
LAG_H = 120       # assumed publication lag of actual generation (Article 16(2)(a), Reg. 543/2013)


def hour_index(ts, nh):
    return ((pd.to_datetime(ts) - T0) / pd.Timedelta("1h")).astype(int).clip(0, nh).values


def physical_labels(df, G, uidx, K, cmax, gen_cut_h=None):
    """Generation-supported overstatement label S_i (eq. 6) and its ingredients.

    df    : DataFrame with columns unit, hs2, he2
    G     : unit-hour generation array (MW), NaN where not published
    uidx  : dict unit -> row of G
    K     : array, capacity used in the margin DELTA*K
    cmax  : array, maximum announced remaining capacity of the first version
    gen_cut_h : optional hour index; generation at hours >= gen_cut_h is treated as unpublished
    Returns dict with S (0/1), obs (G_i), ex (hours above threshold), Wn (|W_i|).
    """
    nh = G.shape[1] - 1
    a = hour_index(df.hs2, nh); b = hour_index(df.he2, nh)
    r = df.unit.map(uidx).values
    Wn = np.maximum(b - a, 0)
    obs = np.zeros(len(df)); ex = np.zeros(len(df))
    for ui in np.unique(r[~pd.isna(r)]).astype(int):
        ii = np.where(r == ui)[0]
        g = np.asarray(G[ui], dtype=np.float64)
        if gen_cut_h is not None:
            g = np.where(np.arange(len(g)) < gen_cut_h, g, np.nan)
        has = ~np.isnan(g); g0 = np.nan_to_num(g, nan=-1e9)
        ch = np.concatenate([[0], np.cumsum(has)])
        obs[ii] = ch[b[ii]] - ch[a[ii]]
        for i in ii:
            if b[i] > a[i]:
                ex[i] = (g0[a[i]:b[i]] > cmax[i] + DELTA * K[i]).sum()
    S = ((obs >= MIN_OBS) & (ex / np.maximum(Wn, 1) >= ALPHA)).astype(int)
    return dict(S=S, obs=obs, ex=ex, Wn=Wn)


def dispatch_proxy(df, G, uidx, K, gen_cut_h=None):
    """Lagged dispatch propensity proxy.

    run30 : share of published hours in [p-LAG_H-720 h, p-LAG_H) with generation > DELTA*K
            (NaN if fewer than 48 published hours).
    runpre: 1 if generation in the hour before p-LAG_H exceeded DELTA*K (NaN if unpublished).
    """
    nh = G.shape[1] - 1
    p = hour_index(pd.to_datetime(df.p1).dt.floor("h"), nh)
    r = df.unit.map(uidx).values
    run30 = np.full(len(df), np.nan); runpre = np.full(len(df), np.nan)
    for ui in np.unique(r[~pd.isna(r)]).astype(int):
        ii = np.where(r == ui)[0]
        g = np.asarray(G[ui], dtype=np.float64)
        if gen_cut_h is not None:
            g = np.where(np.arange(len(g)) < gen_cut_h, g, np.nan)
        has = ~np.isnan(g); g0 = np.nan_to_num(g, nan=-1e9)
        ch = np.concatenate([[0], np.cumsum(has)])
        for i in ii:
            hi = max(p[i] - LAG_H, 0); lo = max(hi - 720, 0); av = ch[hi] - ch[lo]
            if av >= 48:
                run30[i] = ((g0[lo:hi] > DELTA * K[i]) & has[lo:hi]).sum() / av
            pr = max(hi - 1, 0)
            runpre[i] = float(g[pr] > DELTA * K[i]) if has[pr] else np.nan
    return run30, runpre


def asof_realized_share(con, S, Kcol, Lcol, tcol, cut=None, src="src"):
    """As-of realized share r_i(t) (eq. 3) computed in DuckDB from all versions published by t.

    S: DataFrame with ev, unit, hs2, he2 and the columns named by Kcol (capacity), Lcol (announced
    loss of the first version) and tcol (as-of time). cut: optional publication cutoff (truncation).
    """
    con.register("S_", S[["ev", "unit", "hs2", "he2", Lcol, Kcol, tcol]].rename(
        columns={"ev": "j", Kcol: "K", Lcol: "L", tcol: "t"}))
    pubf = f"and o.pub < timestamp '{cut}'" if cut else ""
    q = f"""
    with H as (select j, unit, K, L, t, unnest(generate_series(hs2, he2 - interval 1 hour, interval 1 hour)) h from S_),
    ce as (select distinct S_.j, o.ev from S_ join {src}.outv o on o.unit=S_.unit and o.ts0 < S_.he2 + interval 1 hour
           and o.ts1 > S_.hs2 - interval 1 hour and o.pub<=S_.t {pubf}),
    lv as (select ce.j, ce.ev, max(o.ver) ver from ce join {src}.outv o on o.ev=ce.ev, S_ where S_.j=ce.j and o.pub<=S_.t {pubf}
           group by ce.j, ce.ev),
    iv as (select lv.j, date_trunc('hour', o.ts0 + interval 3599999 millisecond) c0,
           date_trunc('hour', o.ts1 + interval 3599999 millisecond) c1, o.cap
           from lv join {src}.outv o on o.ev=lv.ev and o.ver=lv.ver where o.st='Active'),
    a as (select H.j, H.h, min(H.K) K, min(H.L) L, least(min(H.K), coalesce(min(iv.cap), min(H.K))) av
          from H left join iv on iv.j=H.j and iv.c0 <= H.h and iv.c1 > H.h group by H.j, H.h)
    select j ev, sum(K-av)/(count(*)*min(L)) r from a group by j"""
    out = con.execute(q).df(); con.unregister("S_")
    return out


def history_rate(df, lab, mcol, prior, K=5):
    """As-of unit-history rate (eq. 9): labels enter only after their maturity time mcol < p1.

    Shrunk to a global prior (running mean of matured labels once >= 100 exist; else `prior`).
    df must be sorted by p1.
    """
    H = df[["unit", mcol, lab]].rename(columns={mcol: "t"}).sort_values("t", kind="stable").copy(); H["one"] = 1.0
    G_ = H[["t", lab]].copy(); G_["gs"] = G_[lab].cumsum(); G_["gn"] = np.arange(1, len(G_) + 1)
    H["cn"] = H.groupby("unit").one.cumsum(); H["cs"] = H.groupby("unit")[lab].cumsum()
    x = pd.merge_asof(df[["p1", "unit"]], H[["t", "unit", "cn", "cs"]].rename(columns={"t": "p1"}),
                      on="p1", by="unit", allow_exact_matches=False)
    gg = pd.merge_asof(df[["p1"]], G_[["t", "gs", "gn"]].rename(columns={"t": "p1"}), on="p1", allow_exact_matches=False)
    pri = np.where(gg.gn.fillna(0) >= 100, gg.gs / gg.gn.clip(lower=1), prior)
    return (x.cs.fillna(0).values + K * pri) / (x.cn.fillna(0).values + K)
