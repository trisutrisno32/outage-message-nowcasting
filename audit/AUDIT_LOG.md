# Final Result Manifest (version 5, submitted manuscript)

Each table and figure of the article, the file in this repository that holds its numbers, and the code that produced it.
`final/` = clean final-results pipeline; "history nb, cell n" = code cell n (counted from 0) of
`notebooks/analysis_full_history.ipynb`. `results/reproduced/` holds the outputs of a complete run of `final/` in a
fresh process (log: `results/reproduced/run_log.txt`).

| Article item | Result file | Produced by |
|---|---|---|
| Table I (Scopus search) | `literature_search/table_scopus_search.csv`, record lists in `literature_search/` | Scopus exports of 2–3 Dec 2026 |
| Table II (positioning) | text table, sources cited | — |
| Table III (sample) / Table IV (sample flow) | `results/tables/table_sample_flow.csv`, `table_training_samples.csv` | history nb, cells 209 and 173 |
| Table V (features) | definitions; computed in `analysis_dataset.parquet` | history nb, cells 110–118, 170–172 |
| Table VI (invariance) | `results/tables/table_invariance_v5.csv`; reproduced `results/reproduced/s2_invariance.csv` | `final/invariance.py` (stage s2) |
| Fig. 2 (label diagnoses) | `results/figures/fig_labels.pdf`, `results/tables/table_censoring.csv` | history nb, cells 65 and 172 |
| Table VII (main results), Fig. 3 | `results/tables/table_headline_v3.csv`; reproduced `results/reproduced/s4_headline.csv` | history nb, cells 173–174 (figure: 187); `final/stages.py` s4 |
| Table VIII (ablation) | `results/tables/table_ablation_v5.csv` (= `results/reproduced/s5_ablation.csv`; M4 = stored main predictions) | `final/stages.py` s5 (earlier unsorted fit: `table_ablation_v4.csv`, history nb cell 201) |
| Canonical-order refit (ablation footnote) | `results/reproduced/s3_refit_vs_stored.csv` | `final/stages.py` s3 |
| Table IX (subsets), Table X (propensity) | `results/tables/table_pu_label_by_dispatch_v3.csv`, `table_propensity_v3.csv` | history nb, cell 180 |
| Table XI (duration MAE) | `results/tables/table_mae_horizon_v3.csv`, `table_mae_horizon_v3_median.csv` | history nb, cells 182, 189 |
| Table XII, Fig. 4 (aggregation, common origin) | `results/tables/table_common_origin_v3.csv` | history nb, cells 177–178 (figure: 187) |
| Table XIII (leave-one-country-out) | `results/tables/table_loco_v5.csv` (= `results/reproduced/s6_loco.csv`) | `final/stages.py` s6 (earlier unsorted fit: `table_loco_v3.csv`, history nb cell 176) |
| Fig. 5 (reliability) | `results/tables/table_calibration_v3.csv` | history nb, cells 179 and 188 |
| Figs. 6–7 (SHAP) | `results/tables/shap_importance_v3.csv`, `table_shap_stability.csv` | history nb, cells 181, 184, 190 |
| Table XIV (previous-year capacity) | `results/tables/table_historical_capacity_v5.csv`, `table_historical_capacity_v5_info.csv`; reproduced `results/reproduced/s7_capacity*.csv` | `final/capacity_sensitivity.py` (stage s7) |
| Label consistency (Section on labels) | `results/tables/table_label_consistency.csv`; reproduced `results/reproduced/s1_label_consistency.csv` | `final/labels.py` (stage s1) |
| References check | `results/tables/reference_check_final.csv` | Crossref lookups, 8 Dec 2026 |

## V5 changes (December 2026, fourth review)

1. **Physical-label "mismatches" of the V4 audit were an audit error.** The V4 audit cell compared the stored labels
   with labels computed from a capacity array (`cmax`) that was not aligned with the message rows. With the canonical
   functions in `final/labels.py` (margin 0.05·K_u, K_u = median master-data capacity of the unit), all stored
   generation-supported labels are reproduced exactly (`table_label_consistency.csv`: 0 mismatches). The V4 manuscript
   change that put publication-year capacity into the label definition was therefore reverted; the labels always used K_u.
2. **One set of label functions.** Training labels, test labels, the invariance test and the capacity sensitivity call the
   same functions (`final/labels.py`). Recomputation reproduces the stored training values for all 370,849 messages
   (maximum difference of the realized share 3×10⁻¹⁵).
3. **Invariance test rerun** with the canonical functions at both cutoffs: links 631,644 (2021) and 658,099 (2022),
   identical with and without truncation; chain and as-of labels identical to the stored ones.
4. **Historical-capacity sensitivity rerun in full**: previous-year capacity replaces K_u in lost capacity, eligibility,
   share lost, total-outage flag, capacity feature, realized shares, labels, dispatch proxy and history features; all
   models refitted (`final/capacity_sensitivity.py`). Results in Table XIV.
5. **Canonical row order.** The final scripts sort rows by publication time and message identifier (histogram binning
   subsamples rows by position, so row order matters). Refitting the main models in that order changes test AUC by
   −0.002 (overstatement), −0.002 (extension), −0.001 (cancellation) and 0.000 (generation-supported); headline tables keep
   the original main-model predictions. The ablation (M1–M3, M5) and leave-one-country-out tables were replaced by the
   sorted-order refits of the final scripts (changes up to 0.006 in the ablation; in LOCO only the Netherlands rows and
   the pooled column moved, e.g. cancellation NL 0.194 → 0.190; pooled ≥ own now in 10 of 16 comparisons, was 11).
6. Five-day publication lag of generation data stated as an assumption (the snapshot holds no first-publication times);
   PU formulation written conditional on G_i ≥ 6; novelty claims limited to the searched literature.
7. **References.** All 63 cited references checked against Crossref on 8 Dec 2026: 54 DOIs resolve to the cited title, none
   retracted; 9 references have no DOI (regulations, web pages, NeurIPS/JMLR papers, one report)
   (`results/tables/reference_check_final.csv`).
8. **Clean run.** `python -m final.run_all` was run in a fresh Python process (`python -I`) in the study's analysis environment;
   all seven stages completed in 713 s; log in `results/reproduced/run_log.txt`.

A from-raw-data rebuild in a clean environment was **not** performed; the clean run starts from the analysis dataset.

---

# Audit log — v2 pipeline (Priority I fixes)

All numbers below come from runs in this session (claude-science kernel); cache files under `$CS_WORKDIR/.cache/`.

## 1. Findings of the audit (before any change)
| Item | Finding | Action in v2 |
|---|---|---|
| Generation publication lag | ENTSO-E Art. 16(2)(a) per-unit generation published 5 days after operation; old `run30`/`runpre` used hours up to p1 | `run30c`/`runprec` lagged 120 h (window [p1−840h, p1−120h]); corr. with old run30 = 0.877; 11.2% of propensities clipped at 0.05 |
| Right censoring | publication data run to 2026-11-26, windows end ≤ 2025-11-29 | none needed (documented) |
| History-label maturity | old `known2 = max(pF, he2)` uses the *final* label value at known2 (retrospective) | as-of labels: overstatement at mO = he2+168h (`y_over_168`, 99.39% agreement with final); chain labels at mC = e1+1h+7d (ext 98.52%, cxl 97.37% agreement) |
| Cancel-and-replace chains | old rule: nearest publication within ±2h, no interval check | strict rule: interval overlap (±1h), max overlap, then interval distance, then publication distance; as-of chain walker validated vs strict labels at t=∞ (ext 99.86%, cxl 99.51%, nrep 99.75%; 140 cyclic chains unresolved) |
| Multi-interval messages | 5.4% of messages have varying capacity across intervals; L_i uses minimum capacity | hourly L_i(h) sensitivity (pending) |
| K_u | constant master-data median capacity per unit | text corrected (constant) |
| Missing generation | already treated as W_i^obs in code | notation only |
| Version timeline | `verline.parquet`: 3,426,445 (event, version) rows, 1,216,967 events; 1.6% non-monotone publication times → "latest version" = max version number with pub ≤ t |

## 2. v2 dataset (`v2_dataset.parquet`, 370,849 messages)
- Labels (test, final): `y_over` (T1a), `y_ext4`/`y_cxl4` (strict chains, walker at ∞), `s` (T2), `real_unc` (T1c).
- History features, causal (merge_asof strictly before p1 on maturity time), shrinkage K=5 to an *expanding global* prior (≥100 matured events, else default): `h_over` (as-of y_over_168, mO), `h_ext`, `h_cxl` (as-of chain labels, mC), `h_nver` (versions published ≤ mC).
- `h_n` (all prior messages) is non-stationary; replaced by `h_n365` (messages in prior 365 days).
- Old ex-post-continuation feature `h_ext` (old) dropped. One feature set for all tasks (FV3).
- Training purge: rows with p1 < 2022-01-01 but label maturity ≥ 2022-01-01 removed (5,432 for mO; 5,681 for mC).
- Early stopping on a chronological validation block (not a random 10%).

## 3. First v2 diagnostic (T1a, test p1 ≥ 2022)
| Variant | iters | AUC |
|---|---|---|
| old features, random val, no purge (reproduces old) | 400 | 0.690 |
| old features, chronological val | 188 | 0.652 |
| v2 features, random val | 400 | 0.653 |
| v2 features, chronological val | 140 | 0.633 |
| v2 no history | 165 | 0.601 |
| BASE w/o h_n + h_over only | 126 | 0.665 |
| unit history alone (old / v2) | – | 0.680 / 0.673 |

Interpretation: the old "model > history" T1a margin depended on retrospective history features and random (in-period) validation; under causal features the full GBM does not beat the unit-history baseline for T1a. Hyperparameters now selected on a 2021 chronological validation block (grid: leaves {15,31,63} × min_samples_leaf {20,200,1000} × L2 {0,1}).

## 4. Hyperparameters (chronological validation, train ≤2020 → validate 2021)
Grid differences on validation were small (T1a 0.8146 default vs 0.8184 best). Main models use the default HGB
(63 leaves, min_samples_leaf 20, no L2, lr 0.05) with the number of iterations fixed at the validation-optimal value
and refit on the full purged 2015–2021 training set; the validation-tuned configuration is a sensitivity (T1a 0.677, T1b 0.720, cancel 0.725).
Validation AUCs (2021) are far above test AUCs (2022–2025): strong temporal shift (energy-crisis period); per-year test AUC declines (T1a 0.718 in 2022 → 0.641 in 2025).

## 5. v2 headline (test p1 ≥ 2022, 151,230 messages, 500 units; 500 unit-cluster bootstrap reps) — `results/v2/table_headline_v2.csv`
- T1a overstated: model 0.673 [0.624, 0.715] vs unit history 0.673 [0.629, 0.708]; ΔAUC −0.000 [−0.040, 0.040]; PR-AUC 0.308 vs 0.285 (base 0.170).
- T1b extended (strict chains): 0.725 [0.691, 0.754] vs 0.658; ΔAUC +0.067 [0.038, 0.101]; PR 0.364 vs 0.281 (base 0.174).
- True cancellation: 0.725 [0.681, 0.763] vs 0.656; ΔAUC +0.069 [0.049, 0.096]; PR 0.400 vs 0.299 (base 0.192).
- T2 physical overstatement, high-observability subset (lagged dispatch proxy; n=11,626, pos 0.209): PU 0.730 [0.659, 0.789] vs ex-post model 0.551; Δ +0.179 [0.054, 0.277]. DE (n=4,950): 0.731 vs 0.474, Δ +0.257 [0.113, 0.354].
- T1c message-level MAE: announced 57.19 MW, model 55.99 MW (−2.1% [1.2, 3.3]).

## 6. Priority II results so far
- Full vs high-observability characteristics — `table_full_vs_highobs.csv` (subset: longer outages, median 62 h vs 10 h; more DE, coal/gas; higher overstatement rate 0.239 vs 0.170).
- Hourly MAE by horizon — `table_mae_by_horizon.csv`: model 0.5–0.9 MW below announced in every bin; all 95% CIs of the difference include 0.
- Common-origin country-hour aggregation (203 weekly origins, Monday 00:00 UTC; unit-hour max, country-hour sum; origin bootstrap) — `table_agg_common_origin.csv`: model −9.7 to −10.5% vs announced (CIs exclude 0), but a (country × planned/forced) mean-realisation climatology is as good or better (841 vs 881 MW at 1–24 h).
- SHAP: TreeExplainer (shap 0.54.1) fails on HGB with native categorical splits (string input error; with integer codes additivity error up to 6.56 log-odds) → model-agnostic PermutationExplainer on the main HGB (log-odds output), additivity exact to machine precision.
- LOCO (`table_loco_ci.csv`, 200 unit-bootstrap reps): out-of-country AUC falls below in-domain for every country/target except NL/PL where n is small; e.g. DE T1a 0.546 [0.488, 0.620] vs in-domain 0.697; IT cancel 0.720 vs 0.726. LOCO is *not* zero-shot: target-country unit histories still enter as features.
- Propensity sensitivity (`table_propensity_sensitivity.csv`): in the high-observability subset (where the evaluation label is near-complete) M1/M2 0.730 vs M3 (lagged e) 0.724 for every clip level; outside it the observed label is itself incomplete, so M3's lower AUC against it is not evidence either way. Clipped share: 9.8% (0.05), 14.8% (0.1), 26.3% (0.2). Label rate rises with lagged dispatch (0.063 → 0.272) while the message-level overstatement rate does not (0.19–0.24): labelling is dispatch-dependent (SAR), supporting the proxy.
- Reliability (`table_calibration.csv`, `fig_reliability_v2.png`): rolling monthly isotonic recalibration lowers ECE 0.050→0.013 (T1a), 0.021→0.011 (T1b), 0.050→0.012 (cancel); AUC unchanged.
- Direct SHAP (`shap_importance_v1_v2.csv`, `fig_shap_importance_v2.png`, `fig_shap_dependence_v1_v2.png`): permutation SHAP on the main HGB; additivity ≤ 9e-15 (one v1 model 2.7e-4 from probability clipping).
- Ablation (`table_ablation.csv`): T1a message-only 0.664, + target history 0.677, full 0.673, unit history alone 0.673; T1b 0.702 → 0.725 (full); cancel 0.663 → 0.725; T2 message-only 0.756 > full 0.730.
- Multi-interval (`table_multiinterval_sensitivity.csv`): 20,131 messages (5.43%) have varying first-version capacity; hourly L_i(h) changes their label in 6.0% of cases; test base 0.1705 → 0.1661; T1a AUC 0.673 → 0.670 (model and history alike).
- Chain validation (`table_chain_validation.csv`): 98.7% of cancelled events have >1 raw candidate (median 39) → the old nearest-publication rule was ambiguous; strict links 742,420; 80.7% identical intervals; 98.8% same planned/forced type; 43.3% of finally-cancelled sample messages are in fact replaced.
- Common-origin aggregation, corrected (`table_agg_common_origin.csv`, v2): the first version used the *median* (absolute-error) realisation model, which is inappropriate for sums. With a mean (squared-error) realisation model (`p3_mean`, 120 iterations), country-hour MAE over 203 weekly origins × 1–168 h falls from 796.7 MW (announced) to 475.5 MW: −40.3% [38.1, 42.4]; country × type climatology −18.0% [16.9, 19.1]; country bias −17.3%; model minus climatology +22.3 pp [20.5, 23.9]. By horizon: 1–24 h −40.8%, 25–72 h −40.2%, 73–168 h −40.2%. By country: DE −50.4%, IT −37.5%, NL −20.2%, PL −39.1%. Mean signed error after correction remains +629 MW in IT (announced +1,146 MW). Median model: −10.1% (reported as sensitivity).

## 7. Old → new headline comparison
| Quantity | v1 (manuscript) | v2 (audited) |
|---|---|---|
| T1a overstated: model vs history | 0.693 vs 0.680 (Δ 0.013, n.s.) | 0.673 vs 0.673 (Δ 0.000 [−0.040, 0.040]) |
| Extension: model vs history | 0.719 vs 0.656 (Δ 0.063) — base 12.2% (old chains) | 0.725 vs 0.658 (Δ 0.067 [0.038, 0.101]) — base 17.4% (strict chains) |
| True cancellation | 0.690 vs 0.679 (n.s.) — base 25.3% | 0.725 vs 0.656 (Δ 0.069 [0.049, 0.096]) — base 19.2% |
| Physical overstatement, high-obs (all) | PU 0.672 vs revision model 0.580 | PU 0.730 vs 0.551 (Δ 0.179 [0.054, 0.277]); subset now defined with lagged dispatch |
| Physical, DE | 0.711 vs 0.537 | 0.731 vs 0.474 (Δ 0.257 [0.113, 0.354]) |
| Country-hour MAE reduction | 43.2% (per-message windows) / 10.7% within 48 h | 40.3% at common weekly origins (1–168 h), 40.8% at 1–24 h; climatology 18.0% |
| LOCO | point estimates only | CIs; transfer fails for DE/IT revision targets; physical DE 0.597 vs in-domain 0.731 |

# V3 audit (second internal review, 7 Dec 2026)

## C1 Physical label
- Old: S = 1[G>=6 and (#hours g>c+0.05K among observed hours)/G >= 0.5] — denominator G (observed hours) ≠ |W| of the latent target, so S=1 did not imply Z=1. Reproduced exactly (100%).
- New: S = 1[G>=6 and #(observed hours with g > c_max + 0.05K)/|W| >= 0.5], c_max = largest first-version announced capacity (conservative for multi-level messages). Since g <= physical capability, S=1 ⇒ Z=1 by construction.
- Label rate 10.03% → 8.80%; 87.7% of old positives kept; no new positives. Higher-observability test base rate 20.9% → 14.7%.

## C2 Algorithm 1 (as-of replacement map)
- Old links were built from each event's *final* cancelling version (retrospective). 51,585 events are re-activated after a cancellation, so the final version is not knowable earlier.
- New: one link per non-active version k (cancellation time κ = pub of k, interval of k); candidates restricted to |p_r − κ| ≤ 2 h, p_r > p_e (first publication), same unit, interval overlap ±1 h; link usable only from κ + 2 h (ρ_t). Walker uses the link of the latest version in force at t.
- "140 cyclic chains" were not cycles: the old walker stopped after 60 steps; the longest chain is 71 links. With p_r > p_e on every edge, cycles are impossible; the new walker resolves all chains (0 unresolved).
- First version defined as earliest *published* version (1.6% non-monotone version numbering); this was needed for exact truncation invariance.
- Truncated-data invariance test (data physically cut at 2022-01-01): all 658,099 links available before the cutoff identical, 0 extra; as-of chain labels of all 213,938 messages matured before the cutoff identical (0 mismatches).
- Labels: extension 17.3% → 17.6% (agreement 99.7%), true cancellation 26.9% → 26.6% (99.3%).

## C3 Installed capacity
- 667 units: 409 constant yearly master-data capacity, 258 with any change, 169 with change >5% (15.7% of messages); max relative change 99.3% (master-data errors). For 11.1% of messages the capacity of the publication year differs from K_u by >1% (4.8% by >5%).
- Feature log K_u replaced by log capacity of the publication year (ex-ante master data). Labels keep constant K_u (consistent with the ex-post availability series); sensitivity: evaluation excluding the 169 units with changes >5% (see results).

## C4 Training labels and cutoffs
- Old as-of overstatement labels (y_over_168) were validated only against final labels. Reimplemented from eq. (2) using only versions published by m (no use of the snapshot's 'superseded' flag); a ceiling bug (3.6 s instead of 1 h) found in the first reimplementation and fixed.
- Reimplementation at T_obs agrees with final labels 99.7%; truncated-data invariance (3,000 messages, data cut at 2022-01-01): max |Δr| 2e-15.
- All training now uses as-of labels at maturity (overstatement y_over_asof; chains y_ext5_m, y_cxl5_m; realised share r_asof); test uses final snapshot labels. Iteration selection (cutoff 2021) uses as-of labels matured before 2021 / 2022.
- Rolling recalibration fitted on as-of labels matured before each month.
- Training sizes: T1a 214,187; chain targets 213,938; physical 134,701 (G>=6); regression 214,187.

## M1 Right censoring
- Sample filter keeps announced end ≤ 2025-11-30 (known at publication), so every maturity time is ≤ 2025-12-08 < T_obs = 2026-11-26: 0 right-censored test messages for every target (table_censoring.csv). Common origins end 17 Nov 2025 so that the 168-h horizon ends before 30 Nov 2025.

## V3 results (all from runs on 7 Dec 2026; files in results/v3/)
- Headline (table_headline_v3.csv; 500 unit-bootstrap reps): extension GBM 0.725 vs history 0.659 (Δ 0.066 [0.035, 0.102]), vs LR 0.675 (Δ 0.050 [0.020, 0.080]); true cancellation 0.738 vs 0.658 (Δ 0.081 [0.060, 0.108]), vs LR 0.730 (Δ 0.008 [−0.013, 0.031], n.s.); revision overstatement 0.668 vs 0.670 (Δ −0.002 [−0.049, 0.042]); climatology 0.55–0.58.
- Generation-supported (new label; higher-observability n=11,626, base 14.7%): observed-positive classifier 0.763 vs revision-label model 0.562 (Δ 0.201 [0.008, 0.384]); DE 0.785 vs 0.655. Message-only 0.758 (Δ −0.005 [−0.072, 0.055]); chosen model by 2021 validation (0.744 vs 0.742).
- Propensity: SAR 0.759 vs 0.763 in subset; label rate by dispatch 5.6% → 23.6%.
- Common origin (table_common_origin_v3.csv, covered domain): B1 1,045 MW; P 550 (−47.4% [45.8, 48.9]); B2 latest active versions 293 (−72.0%); B3 275 (B2 −6.0% [4.6, 7.2]); P is 87.6% worse than B2 → operational claim revised.
- Message-level (median regressor): 0.1–0.3 MW gains, n.s.; mean regressor +10.8–18.7 MW.
- LOCO (table_loco_v3.csv) with paired CIs vs history; pooled ≥ own in 11/16.
- Calibration: ECE 0.050→0.013, 0.022→0.016, 0.051→0.015.
- SHAP: permutation, 500 msgs, bg 100, 500 evals; additivity ≤1.3e-14; stability Spearman ≥0.98, top-5 identical, ≤3.8% change between (100,500) and (100,1000). Late-window duration SHAP 8.6 vs 0.1 log-odds for ≤1.5 h messages.
- Capacity sensitivity (excluding 169 units): overstatement 0.700 vs history 0.668; T2 revision-label comparator 0.699.
- DOI verification: Crossref reported "busy" and doi.org refused from this machine in two attempts; Scite requires a paid plan → reference DOIs could not be re-verified in this session.

# V4 audit (third internal review, 7 Dec 2026)

## A1–A2 Installed capacity
- Uses of capacity: K_u (constant median of yearly master data) enters the realized share/overstatement labels, eligibility (lost ≥ 5% of K_u), the share-of-capacity-lost feature (lost/K_u) and the dispatch threshold of the propensity proxy (g > 0.05 K_u). The capacity feature uses publication-year capacity K_year.
- Finding: the stored generation-supported label uses the margin 0.05·K_year (publication-year capacity), not 0.05·K_u as V3 text said. Reimplementation with K_year reproduces stored labels except 49 messages (missing K_year); with K_u, 5,818 differ. Manuscript now defines both Z and S with K̃_i = K_year (so S ⇒ Z still holds).
- Historical-capacity rerun (K_hist = previous-year master capacity; earliest year as fallback for 4.09%): 8.66% of messages differ from K_u by >1% (4.01% by >5%); 38 messages fail eligibility; as-of overstatement labels agree 99.73%, physical 99.99%, dispatch proxy r = 0.9999. Paired AUC differences (500 unit-cluster bootstrap reps, seed 0): table_historical_capacity.csv.
- Capacity-stable subset (exclude 169 units with >5% change), paired CIs (500 reps, seed 0): table_capacity_stable_paired.csv. Revision overstatement 0.700 vs history 0.668, Δ 0.032 [0.013, 0.054] (significant); generation-supported vs revision-label 0.758 vs 0.699, Δ 0.059 [−0.015, 0.141] (n.s.).

## A3 Extended truncated-data invariance (table_invariance_extended.csv)
- Cutoffs 2021-01-01 and 2022-01-01; generation truncated at cutoff − 120 h. Recomputed from truncated data and compared with full-data values: first versions (188,289 / 219,619 identical), as-of chain labels (181,225 / 213,938, 0 mismatches), as-of version counts (0 mismatches), as-of realized shares (181,403 / 214,187; max |Δ| 5.3e-15 / 3.3e-15; 0 label mismatches), generation-supported labels (0 mismatches), lagged dispatch proxy (max |Δ| 0; equals stored run30c exactly), unit-history features h_over, h_ext, h_cxl, h_nver (max |Δ| 0). Links available before 2022: 658,099/658,099 identical.
- Not covered: master-data capacity (no publication times), static message/calendar features read from the first version.

## A4 SCAR wording
- ĝ/c used c = P(S=1) in training (observed label frequency), not P(S=1|Z=1). Renamed "constant-rescaled observed-positive score (SCAR-inspired)"; same ranking as ĝ.

## A5 Denominators (table_sample_flow.csv)
- S=1: 8.80% of 370,849; 13.51% of 241,546 with G≥6; training matured physical set 134,701 (17.64%); test 5.34% of 151,230, 7.90% of 102,146 with G≥6, 14.68% of the 11,626 higher-observability subset.
- Right-censoring wording replaced by "All test messages satisfied the predefined label-maturity requirement before the observation cutoff. Nevertheless, the final reported record remains conditional on the available data snapshot."

## B6–B10
- B6: message-only physical AUC is 0.758 in both table and text (V4 ablation, M1 = stored p_T2msg).
- B7: LOCO pooled ≥ own in 11/16 from unrounded AUCs; DE and NL revision overstatement differ < 0.0005 (shown as ties).
- B8: e1 ≤ 30 Nov 2025 filter part of the sample definition since V1 (max e1 in sample 2025-11-29 23:00), so no change in n.
- B9: paired CIs for capacity-stable subset (above).
- Ablation re-run with validation-selected iterations per variant (table_ablation_v4.csv). Tcx M4 refit 0.741 vs main 0.738 (row-order effect in histogram binning); main value reported with footnote.

## Algorithm 1 documentation
- Non-active statuses: Cancelled 949,621 versions, Withdrawn 97,997. Final tie-break: message identifier. Many-to-one allowed (303,925 of 393,895 successors have >1 source). Candidate interval = envelope of the first version. Called heuristic.

## D References
- 61 cited references; DOIs re-checked against Crossref: 52 verified by the helper; Desideri 2023, Klyve 2023, Sowiński 2025 confirmed via Crossref records fetched separately; Lerede 2024 DOI confirmed via an index record (retraction status not checked). cox1972 and kunsch1989 remain in the .bib but are not cited (not printed).

## C14 Scopus searches (8 Dec 2026, from the author's Scopus exports/result lists)
- Q1–Q3 run 3 Dec 2026 (CSV exports with abstracts); Q4–Q6 run 2 Dec 2026 (PDF result lists). Counts: Q1 833, Q2 3, Q3 34, Q4 27, Q5 6, Q6 18.
- Screening (table_scopus_search.csv): Q1 132 power/energy by title+abstract keyword screen (spot-checked; 696 of the other 701 match "remit*" in unrelated senses), 6 mention outages, 1 uses generation unavailability messages (Zema & Sulich 2026). Q2: 3 records, none on market messages. Q3: 11 energy applications of PU learning (manual list scopus_q3_pu_energy.csv), none on generator availability. Q4–Q6: relevant studies Zema 2026, Gjorgiev 2025, Deakin 2022, Valitov & Maier 2020.
- Added references valitov2020 (10.1016/j.eneco.2020.104785) and deakin2022 (10.1109/PMAPS53380.2022.9810629), both verified against Crossref (no retraction notices).
