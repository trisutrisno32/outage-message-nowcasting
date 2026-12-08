"""Historical-capacity sensitivity analysis: every capacity-dependent quantity recomputed with K_hist.

K_hist(i) = master-data capacity of the unit in the year before publication; if no such record
exists, the earliest available yearly value is used (this fallback may use information published
after p_i, so the analysis is a sensitivity check, not an as-of reconstruction of capacity).

Recomputed with K_hist: announced loss L_i = max(K_hist - c_i^1, 0); eligibility L_i >= 5% K_hist;
share of capacity lost; total-outage indicator (c_i^1 <= 1% K_hist); log capacity; as-of and final
realized shares (capacity K_hist, denominator L_i); revision-overstatement labels; margin of the
generation-supported label; dispatch proxy threshold; and all unit-history features, which are
rebuilt on the K_hist-eligible sample. Unchanged (capacity-free): message timing, windows,
chain labels, version counts, c_max.

Limitation: the analytical sample was selected with K_u, so messages that would be eligible only
under K_hist are not added; messages that fail the K_hist eligibility rule are removed.
"""
import numpy as np, pandas as pd
from . import labels as L
from . import models as Mo

TOBS = pd.Timestamp('2026-11-26 23:59')


def k_hist(E, Y):
    """Y: yearly master data (unit, yr, mcap)."""
    yr = pd.to_datetime(E.p1).dt.year
    prev = Y.rename(columns={'mcap': 'K_prev'}).copy(); prev['yr'] = prev.yr + 1
    k = pd.DataFrame({'unit': E.unit.values, 'yr': yr.values}).merge(prev, on=['unit', 'yr'], how='left')
    first = Y.sort_values('yr').groupby('unit').mcap.first()
    fallback = k.K_prev.isna().values
    return k.K_prev.fillna(k.unit.map(first)).values, fallback


def build(E, Y, con, G, uidx, cmax):
    """Return the K_hist dataset (eligible messages only) with recomputed labels and features."""
    old = ['r_asof_h', 'r_fin_h', 'y_over_asof_h', 'y_over_h', 's_h', 'run30h', 'runpreh', 'h_over_h', 'lmcap_h',
           'lostfrac_h', 'K_hist', 'K_prev', 'cmax', 'ph_T1a', 'ph_T1b', 'ph_Tcx', 'ph_T2']
    E = E.drop(columns=[c for c in old if c in E.columns]).copy()
    E['K_h'], E['K_h_fallback'] = k_hist(E, Y)
    E['lost1_h'] = np.maximum(E.K_h - E.cap1, 0)
    elig = (E.lost1_h >= 0.05 * E.K_h).values
    out = {'n_all': len(E), 'n_ineligible_khist': int((~elig).sum()), 'fallback_share': float(E.K_h_fallback.mean())}
    E['cmax_'] = cmax
    E = E.loc[elig].copy()
    E['lostfrac'] = E.lost1_h / E.K_h
    E['full'] = (E.cap1 <= 0.01 * E.K_h).astype(int)
    E['lmcap'] = np.log1p(E.K_h)
    X = E[['ev', 'unit', 'hs2', 'he2', 'lost1_h', 'K_h', 'mO']].copy(); X['TOBS'] = TOBS; X = X.sort_values('unit')
    Ra = pd.concat([L.asof_realized_share(con, X.iloc[k:k + 25000], 'K_h', 'lost1_h', 'mO') for k in range(0, len(X), 25000)]).rename(columns={'r': 'r_asof_h'})
    Rf = pd.concat([L.asof_realized_share(con, X.iloc[k:k + 25000], 'K_h', 'lost1_h', 'TOBS') for k in range(0, len(X), 25000)]).rename(columns={'r': 'r_fin_h'})
    E = E.merge(Ra, on='ev').merge(Rf, on='ev')
    out['label_asof_agree'] = float(((E.r_asof_h.clip(upper=1) < 0.5).astype(int) == E.y_over_asof).mean())
    out['label_final_agree'] = float(((E.r_fin_h.clip(upper=1) < 0.5).astype(int) == E.y_over).mean())
    E['y_over_asof'] = (E.r_asof_h.clip(upper=1) < 0.5).astype(int)
    E['y_over'] = (E.r_fin_h.clip(upper=1) < 0.5).astype(int)
    ph = L.physical_labels(E, G, uidx, E.K_h.values, E.cmax_.values)
    out['physical_agree'] = float((ph['S'] == E.s_v3.values).mean())
    E['s_v3'] = ph['S']
    r30, rpre = L.dispatch_proxy(E, G, uidx, E.K_h.values)
    out['dispatch_corr'] = float(pd.Series(r30).corr(pd.Series(E.run30c.values)))
    E['run30c'] = r30; E['runprec'] = rpre
    E = Mo.canonical_sort(E)
    for c in ['p1', 'mO', 'mC']:
        E[c] = pd.to_datetime(E[c]).astype('datetime64[ns]')
    E['h_over'] = L.history_rate(E, 'y_over_asof', 'mO', 0.2)
    E['h_ext'] = L.history_rate(E, 'y_ext5_m', 'mC', 0.17)
    E['h_cxl'] = L.history_rate(E, 'y_cxl5_m', 'mC', 0.24)
    E['h_nver'] = L.history_rate(E, 'nvc', 'mC', 2.0)
    cnt = E.assign(one=1.0).set_index('p1').groupby('unit', observed=True).one.rolling('365D', closed='left').sum().reset_index()
    E = E.drop(columns=['h_n365']).merge(cnt.rename(columns={'one': 'n365_h'}).groupby(['unit', 'p1']).n365_h.min().reset_index(), on=['unit', 'p1'], how='left')
    E['h_n365'] = np.log1p(E.n365_h.fillna(0))
    E = Mo.canonical_sort(E)
    return E, out


def evaluate(E, B=500, seed=0):
    for c in Mo.CAT:
        E[c] = E[c].astype('category')
    P = {}; iters = {}
    for k, y, mat, obs6 in [('T1a', 'y_over_asof', 'mO', False), ('T1b', 'y_ext5_m', 'mC', False), ('Tcx', 'y_cxl5_m', 'mC', False), ('T2', 's_v3', 'mO', True)]:
        P[k], iters[k] = Mo.fit_es(E, Mo.FV3, y, mat, obs6)
    te = (E.p1.values >= Mo.C0)
    T = E.loc[te].reset_index(drop=True)
    for k in P:
        T['p_' + k] = P[k][te]
    hi = ((T.obs >= 24) & (T.run30c >= 0.8) & (T.runprec == 1)).values
    rows = []
    for nm, y, a, b, m in [('Rev. overst.', 'y_over', 'p_T1a', 'h_over', np.ones(len(T), bool)),
                           ('Extension', 'y_ext5', 'p_T1b', 'h_ext', np.ones(len(T), bool)),
                           ('True canc.', 'y_cxl5', 'p_Tcx', 'h_cxl', np.ones(len(T), bool)),
                           ('Gen.-supp.', 's_v3', 'p_T2', 'p_T1a', hi)]:
        A, Bv, d, lo, hi_ = Mo.paired_bootstrap(T[y].values[m], T[a].values[m], T[b].values[m], T.unit.values[m], B, seed)
        rows.append(dict(target=nm, n=int(m.sum()), AUC_model=A, AUC_comparator=Bv, delta=d, lo=lo, hi=hi_, iterations=iters[{'Rev. overst.': 'T1a', 'Extension': 'T1b', 'True canc.': 'Tcx', 'Gen.-supp.': 'T2'}[nm]]))
    return pd.DataFrame(rows)
