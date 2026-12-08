"""Model fitting and paired unit-cluster bootstrap used for the final results."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier as HGC
from sklearn.metrics import roc_auc_score

CAT = ['cc', 'ptype', 'atype', 'typ1']
MSG = ['cc', 'ptype', 'atype', 'typ1', 'lead_s', 'ldur', 'lrem', 'lostfrac', 'full', 'lmcap',
       'ph', 'pdow', 'emon', 'ehour', 'emin0', 'nint1']
FV3 = MSG + ['h_n365', 'h_over', 'h_ext', 'h_cxl', 'h_nver']
BASE = dict(learning_rate=0.05, max_leaf_nodes=63, min_samples_leaf=20, random_state=0)
V0 = np.datetime64('2021-01-01'); C0 = np.datetime64('2022-01-01')


def canonical_sort(E):
    """Deterministic row order (publication time, then message identifier)."""
    return E.sort_values(['p1', 'ev'], kind='stable').reset_index(drop=True)


def fit_es(E, F, ytr, mat, need_obs6, mask_extra=None):
    """Early stopping on the 2021 validation year, then refit on all labels matured before 2022.

    need_obs6: restrict to messages with G_i >= 6 (generation-supported target).
    Returns predictions for all rows of E and the selected number of iterations.
    """
    p1 = E.p1.values; m = E[mat].values
    ex = (E.obs >= 6).values if need_obs6 else np.ones(len(E), bool)
    if mask_extra is not None:
        ex = ex & mask_extra
    itr = (p1 < V0) & (m < V0) & ex; iva = (p1 >= V0) & (p1 < C0) & (m < C0) & ex; trn = (p1 < C0) & (m < C0) & ex
    y = E[ytr].values
    cf = dict(BASE, categorical_features=[c for c in CAT if c in F] or None)
    M = HGC(max_iter=1000, early_stopping=True, n_iter_no_change=20, **cf).fit(E.loc[itr, F], y[itr], X_val=E.loc[iva, F], y_val=y[iva])
    Mf = HGC(max_iter=M.n_iter_, early_stopping=False, **cf).fit(E.loc[trn, F], y[trn])
    return Mf.predict_proba(E[F])[:, 1], M.n_iter_


def paired_bootstrap(y, a, b, units, B=500, seed=0):
    """AUC(a), AUC(b), AUC(a)-AUC(b) and its 95% percentile interval over unit-cluster resamples."""
    y = np.asarray(y); a = np.asarray(a); b = np.asarray(b)
    uu, inv = np.unique(units, return_inverse=True); idx = [np.where(inv == k)[0] for k in range(len(uu))]
    rng = np.random.default_rng(seed); d = []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.integers(0, len(uu), len(uu))])
        if y[ii].min() == y[ii].max():
            continue
        d.append(roc_auc_score(y[ii], a[ii]) - roc_auc_score(y[ii], b[ii]))
    A, Bv = roc_auc_score(y, a), roc_auc_score(y, b)
    lo, hi = np.percentile(d, [2.5, 97.5])
    return A, Bv, A - Bv, lo, hi
