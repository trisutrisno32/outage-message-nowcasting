"""Stages that regenerate the final tables of the article from the analysis dataset.

Run all with `python -m final.run_all` (or the notebook notebooks/reproduce_final_results.ipynb).
Stage 0 (raw extracts -> analysis dataset) is documented in README.md.
"""
import os, time, json
import numpy as np, pandas as pd, duckdb
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from sklearn.ensemble import HistGradientBoostingClassifier as HGC
from . import config as cfg, labels as L, models as Mo, invariance as INV, capacity_sensitivity as CS

STORED_PRED = ['p_T1a', 'p_T1b', 'p_Tcx', 'p_T2', 'p_T2msg']


def load():
    E = pd.read_parquet(cfg.DATASET)
    for c in ['p1', 'mO', 'mC', 'e1']:
        E[c] = pd.to_datetime(E[c]).astype('datetime64[ns]')
    G = np.load(os.path.join(cfg.CACHE, 'G.npy'), mmap_mode='r')
    um = pd.read_parquet(os.path.join(cfg.CACHE, 'umap.parquet')); uidx = dict(zip(um.unit, um.ui))
    FV = pd.read_parquet(os.path.join(cfg.CACHE, 'fv_caps.parquet'))
    cmax = E[['ev']].merge(FV, on='ev', how='left').cmax.fillna(pd.Series(E.mcap.values - E.lost1.values)).values
    con = duckdb.connect(); con.execute("SET memory_limit='3GB'; SET threads=2; SET preserve_insertion_order=false").fetchall()
    con.execute(f"attach '{cfg.SRC_DB}' as src (read_only)").fetchall()
    return E, G, uidx, cmax, con


def out(name):
    return os.path.join(cfg.OUT, name)


# ---------------------------------------------------------------- stage 1
def s1_label_consistency(E, G, uidx, cmax, con):
    chk = {}
    ph = L.physical_labels(E, G, uidx, E.mcap.values, cmax)
    chk['physical_label_mismatch'] = int((ph['S'] != E.s_v3.values).sum())
    Ku = E.unit.map(E.groupby('unit').mcap.first()).values
    r30, rpre = L.dispatch_proxy(E, G, uidx, Ku)
    chk['dispatch_maxabs'] = float(np.nanmax(np.abs(r30 - E.run30c.values)))
    chk['dispatch_missing_mismatch'] = int((np.isnan(r30) != np.isnan(E.run30c.values)).sum())
    X = E[['ev', 'unit', 'hs2', 'he2', 'lost1', 'mcap', 'mO']].sort_values('unit')
    R = pd.concat([L.asof_realized_share(con, X.iloc[k:k + 25000], 'mcap', 'lost1', 'mO') for k in range(0, len(X), 25000)])
    M = E[['ev', 'r_asof', 'y_over_asof']].merge(R, on='ev')
    chk['asof_share_maxabs'] = float(np.abs(M.r - M.r_asof).max())
    chk['asof_label_mismatch'] = int(((M.r.clip(upper=1) < 0.5).astype(int) != M.y_over_asof).sum())
    Es = E.sort_values('p1', kind='stable').reset_index(drop=True)
    for lab, m, pr, col in [('y_over_asof', 'mO', 0.2, 'h_over'), ('y_ext5_m', 'mC', 0.17, 'h_ext'), ('y_cxl5_m', 'mC', 0.24, 'h_cxl'), ('nvc', 'mC', 2.0, 'h_nver')]:
        chk[f'{col}_maxabs'] = float(np.abs(L.history_rate(Es, lab, m, pr) - Es[col].values).max())
    chk['n_messages'] = len(E)
    assert chk['physical_label_mismatch'] == 0 and chk['asof_label_mismatch'] == 0
    pd.Series(chk).to_csv(out('s1_label_consistency.csv')); return chk


# ---------------------------------------------------------------- stage 2
def s2_invariance(E, G, uidx, cmax, con):
    db = duckdb.connect(cfg.CHAIN_DB); db.execute("SET memory_limit='2500MB'; SET threads=2").fetchall()
    Es = E.sort_values('p1', kind='stable').reset_index(drop=True)
    cm = Es[['ev']].merge(pd.DataFrame({'ev': E.ev.values, 'c': cmax}), on='ev').c.values
    Ku_unit = E.groupby('unit').mcap.first()
    res = [INV.run(db, con, Es, G, uidx, cm, Ku_unit, c) for c in ['2021-01-01', '2022-01-01']]
    R = pd.DataFrame(res).set_index('cutoff').T; R.to_csv(out('s2_invariance.csv')); db.close(); return R


# ---------------------------------------------------------------- stage 3
TASKS = {'T1a': ('y_over_asof', 'mO', False), 'T1b': ('y_ext5_m', 'mC', False), 'Tcx': ('y_cxl5_m', 'mC', False), 'T2': ('s_v3', 'mO', True)}


def s3_refit_main(E):
    """Refit the main models with canonical row order and compare with the stored predictions."""
    Ec = Mo.canonical_sort(E)
    for c in Mo.CAT:
        Ec[c] = Ec[c].astype('category')
    te = Ec.p1.values >= Mo.C0; hi = ((Ec.obs >= 24) & (Ec.run30c >= 0.8) & (Ec.runprec == 1)).values
    rows = []
    for k, (y, mat, obs6) in TASKS.items():
        p, nit = Mo.fit_es(Ec, Mo.FV3, y, mat, obs6)
        yev = {'T1a': 'y_over', 'T1b': 'y_ext5', 'Tcx': 'y_cxl5', 'T2': 's_v3'}[k]; m = te & hi if k == 'T2' else te
        rows.append(dict(task=k, iterations=nit, AUC_refit=roc_auc_score(Ec[yev][m], p[m]), AUC_stored=roc_auc_score(Ec[yev][m], Ec['p_' + k][m]),
                         max_abs_pred_diff=float(np.abs(p - Ec['p_' + k].values).max())))
    R = pd.DataFrame(rows); R['AUC_diff'] = R.AUC_refit - R.AUC_stored; R.to_csv(out('s3_refit_vs_stored.csv'), index=False); return R


# ---------------------------------------------------------------- stage 4
def s4_headline(E, B=500, seed=7):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import make_pipeline
    te = E.p1.values >= Mo.C0; T = E[te].reset_index(drop=True)
    T['hi'] = ((T.obs >= 24) & (T.run30c >= 0.8) & (T.runprec == 1)).values
    codes, uq = pd.factorize(T.unit); NU = len(uq); rng = np.random.default_rng(seed)
    SPEC = [('T1a', 'y_over', 'h_over'), ('T1b', 'y_ext5', 'h_ext'), ('Tcx', 'y_cxl5', 'h_cxl')]

    def stats(w):
        o = {}
        for k, y, h in SPEC:
            yy = T[y].values
            for nm, col in [('GBM', 'p_' + k), ('LR', 'lr_' + k), ('Clim', 'cl_' + k), ('Hist', h)]:
                o[f'{k} AUC {nm}'] = roc_auc_score(yy, T[col], sample_weight=w)
            for nm in ['LR', 'Clim', 'Hist']:
                o[f'{k} dAUC GBM-{nm}'] = o[f'{k} AUC GBM'] - o[f'{k} AUC {nm}']
        for nm, m in [('all', T.hi.values), ('DE', T.hi.values & (T.cc == 'DE').values)]:
            m = m & (w > 0); yy = T.s_v3.values[m]
            for cn, col in [('PU', 'p_T2'), ('MSG', 'p_T2msg'), ('Rev', 'p_T1a'), ('LR', 'lr_T2'), ('Hist', 'h_over')]:
                o[f'T2 AUC {cn} ({nm})'] = roc_auc_score(yy, T[col].values[m], sample_weight=w[m])
            o[f'T2 dAUC PU-Rev ({nm})'] = o[f'T2 AUC PU ({nm})'] - o[f'T2 AUC Rev ({nm})']
        return o
    pt = stats(np.ones(len(T)))
    reps = pd.DataFrame([stats(np.bincount(rng.integers(0, NU, NU), minlength=NU)[codes].astype(float)) for _ in range(B)])
    H = pd.DataFrame({'est': pd.Series(pt), 'lo': reps.quantile(.025), 'hi': reps.quantile(.975)}); H.to_csv(out('s4_headline.csv')); return H


# ---------------------------------------------------------------- stage 5
def s5_ablation(E):
    Ec = Mo.canonical_sort(E)
    for c in Mo.CAT:
        Ec[c] = Ec[c].astype('category')
    te = Ec.p1.values >= Mo.C0; hi = ((Ec.obs >= 24) & (Ec.run30c >= 0.8) & (Ec.runprec == 1)).values
    spec = {'T1a': 'h_over', 'T1b': 'h_ext', 'Tcx': 'h_cxl', 'T2': 'h_over'}; HALL = ['h_over', 'h_ext', 'h_cxl', 'h_nver']
    yev = {'T1a': 'y_over', 'T1b': 'y_ext5', 'Tcx': 'y_cxl5', 'T2': 's_v3'}; rows = []
    for k, (ytr, mat, phys) in TASKS.items():
        tm = te & hi if phys else te
        for nm, F in {'M1': Mo.MSG, 'M2': Mo.MSG + ['h_n365'], 'M3': Mo.MSG + ['h_n365', spec[k]], 'M5': ['h_n365'] + HALL}.items():
            p, nit = Mo.fit_es(Ec, F, ytr, mat, phys)
            rows.append(dict(task=k, variant=nm, iters=nit, AUC=roc_auc_score(Ec[yev[k]][tm], p[tm])))
        rows.append(dict(task=k, variant='M4 (main, stored predictions)', iters=np.nan, AUC=roc_auc_score(Ec[yev[k]][tm], Ec['p_' + k][tm])))
    A = pd.DataFrame(rows); A.to_csv(out('s5_ablation.csv'), index=False); return A


# ---------------------------------------------------------------- stage 6
def s6_loco(E, B=300, seed=13):
    Ec = E.copy()
    for c in Mo.CAT:
        Ec[c] = Ec[c].astype('category')
    FNC = [f for f in Mo.FV3 if f != 'cc']; CNC = [c for c in Mo.CAT if c != 'cc']
    NIT = {'T1a': 152, 'T1b': 104, 'Tcx': 90, 'T2': 119}   # iterations selected for the main models
    LT = {'T1a': ('y_over_asof', 'y_over', 'mO', 'h_over', False), 'T1b': ('y_ext5_m', 'y_ext5', 'mC', 'h_ext', False),
          'Tcx': ('y_cxl5_m', 'y_cxl5', 'mC', 'h_cxl', False), 'T2': ('s_v3', 's_v3', 'mO', 'h_over', True)}
    p1 = Ec.p1.values; te = p1 >= Mo.C0
    Tm = Ec[te].reset_index(drop=True); Tm['hi'] = ((Tm.obs >= 24) & (Tm.run30c >= 0.8) & (Tm.runprec == 1)).values
    rows = []; rng = np.random.default_rng(seed)
    for k, (ytr, yte, mat, h, phys) in LT.items():
        ex = (Ec.obs >= 6).values if phys else np.ones(len(Ec), bool)
        trn = (p1 < Mo.C0) & (Ec[mat].values < Mo.C0) & ex
        cf = dict(Mo.BASE, categorical_features=CNC, max_iter=NIT[k], early_stopping=False)
        mp = HGC(**cf).fit(Ec.loc[trn, FNC], Ec.loc[trn, ytr])
        for c in ['DE', 'IT', 'NL', 'PL']:
            m = HGC(**cf).fit(Ec.loc[trn & (Ec.cc != c).values, FNC], Ec.loc[trn & (Ec.cc != c).values, ytr])
            mo = HGC(**cf).fit(Ec.loc[trn & (Ec.cc == c).values, FNC], Ec.loc[trn & (Ec.cc == c).values, ytr])
            tm = (Tm.cc == c).values & (Tm.hi.values if phys else True); yy = Tm.loc[tm, yte].values
            PP = {'LOCO': m.predict_proba(Tm.loc[tm, FNC])[:, 1], 'pooled': mp.predict_proba(Tm.loc[tm, FNC])[:, 1],
                  'own': mo.predict_proba(Tm.loc[tm, FNC])[:, 1], 'history': Tm.loc[tm, h].values}
            cd, uq = pd.factorize(Tm.loc[tm, 'unit']); NUc = len(uq); pt_ = {kk: roc_auc_score(yy, v) for kk, v in PP.items()}; bs = []
            for _ in range(B):
                w = np.bincount(rng.integers(0, NUc, NUc), minlength=NUc)[cd].astype(float)
                if (w * yy).sum() == 0 or (w * (1 - yy)).sum() == 0:
                    continue
                bs.append([roc_auc_score(yy, v, sample_weight=w) for v in PP.values()])
            bs = np.array(bs); r = dict(task=k, country=c, n=int(tm.sum()))
            for j, kk in enumerate(PP):
                r[kk] = pt_[kk]
            d = bs[:, 0] - bs[:, 3]; r['d_LOCO_hist'] = pt_['LOCO'] - pt_['history']; r['d_lo'] = np.quantile(d, .025); r['d_hi'] = np.quantile(d, .975)
            rows.append(r)
    R = pd.DataFrame(rows); R['pooled_ge_own'] = R.pooled >= R.own; R.to_csv(out('s6_loco.csv'), index=False); return R


# ---------------------------------------------------------------- stage 7
def s7_capacity(E, G, uidx, cmax, con, B=500, seed=0):
    te = E.p1.values >= Mo.C0; keep = ~E.unit_cap_change5.fillna(False).values
    T = E[te & keep].reset_index(drop=True); hiT = ((T.obs >= 24) & (T.run30c >= 0.8) & (T.runprec == 1)).values
    rows = []
    for nm, y, a, b, m in [('Rev. overst.', 'y_over', 'p_T1a', 'h_over', np.ones(len(T), bool)), ('Extension', 'y_ext5', 'p_T1b', 'h_ext', np.ones(len(T), bool)),
                           ('True canc.', 'y_cxl5', 'p_Tcx', 'h_cxl', np.ones(len(T), bool)), ('Gen.-supp.', 's_v3', 'p_T2', 'p_T1a', hiT)]:
        A, Bv, d, lo, hi = Mo.paired_bootstrap(T[y].values[m], T[a].values[m], T[b].values[m], T.unit.values[m], B, seed)
        rows.append(dict(analysis='capacity-stable', target=nm, n=int(m.sum()), AUC_model=A, AUC_comparator=Bv, delta=d, lo=lo, hi=hi))
    Y = con.execute("select unit, yr, mcap from src.mcap_uy").df()
    EH, info = CS.build(E, Y, con, G, uidx, cmax)
    KH = CS.evaluate(EH, B=B, seed=seed); KH['analysis'] = 'previous-year capacity'
    R = pd.concat([pd.DataFrame(rows), KH], ignore_index=True); R.to_csv(out('s7_capacity.csv'), index=False)
    pd.Series(info).to_csv(out('s7_capacity_info.csv')); return R, info
