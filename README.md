# When Outage Messages Mislead — code and audit log

Code, audit log, result tables, and figures for the article

> T. Sutrisno and D. Anggaini, "When Outage Messages Mislead: Explainable Nowcasting of
> Revisions and Physical Overstatement in European Generation Unavailability Reports,"
> submitted to *IEEE Access*.

The study reconstructs every version of the generation unavailability messages published on
the ENTSO-E Transparency Platform for Germany, Italy, the Netherlands, and Poland (2015–2025)
as of their publication time, links cancel-and-replace chains, and nowcasts at first
publication (i) how a message will be revised (extension, true cancellation, overstatement in
later revisions) and (ii) whether generation data will reveal the announced loss as overstated
(positive-unlabeled learning). Explanations use permutation SHAP on the main
HistGradientBoosting models.

## Repository layout

| Folder | Contents |
|---|---|
| `final/` | Clean final-results pipeline (no dependence on the analysis environment used during the study): canonical label functions (`labels.py`), invariance test (`invariance.py`), models and bootstrap (`models.py`), historical-capacity sensitivity (`capacity_sensitivity.py`), and the stages that regenerate the final tables (`stages.py`, `run_all.py`). |
| `notebooks/reproduce_final_results.ipynb` | Notebook that runs the `final/` stages in order. |
| `notebooks/analysis_full_history.ipynb` | Historical audit record: every analysis cell of the study (V1–V4) in the order it was run, with recorded outputs, including failed cells, debugging, and superseded analyses. It is not meant to be run top to bottom; some cells load figure-style helpers from the authoring environment and fall back to plain Matplotlib when they are absent. |
| `download/` | Scripts to obtain the public ENTSO-E inputs (File Library and REST API). Credentials are requested at run time and never stored. Comments are partly in Indonesian. |
| `pipeline/` | DuckDB/Python scripts that load the raw extracts and build the version, capacity, hourly availability, and generation tables (`prep_out.py`, `master_cap.py`, `prep_gen.py`, `build_avail.py`, `sens_reissue.py`), plus scripts of a companion descriptive study of the same data. |
| `audit/AUDIT_LOG.md` | Final Result Manifest (which file supports which table) followed by the chronological audit of all methodological changes. |
| `results/tables/`, `results/figures/` | Result files behind the tables and figures of the article; `results/reproduced/` holds the outputs and log of the clean re-run of `final/`; `results/tables/reference_check_final.csv` is the Crossref check of all cited references. |
| `literature_search/` | Scopus queries, counts, screening results, and record identifiers (EID, DOI) of Q1–Q3. Abstracts are not redistributed. |
| `data/` | How to obtain the data, and `manifest.csv` with file sizes, SHA-256 checksums, row counts, and last update times of the raw extracts used. No ENTSO-E data are redistributed. |

## Reproducing the analysis

**Stage 0 — raw extracts to the analysis dataset.**
1. Create an environment with Python 3.13 and `pip install -r requirements.txt`.
2. Download the inputs with the scripts in `download/` into `data/raw/` and check them against `data/manifest.csv`
   (the File Library is updated over time, so a later download may differ from the snapshot used here, whose latest
   message version was published on 26 November 2026). Expected file names: `outages.csv.gz` and `out2024.csv.gz`
   (15.1.A–D), `gen1.csv.gz` and `gen2.csv.gz` (16.1.A, split by `split_generation.py`), `installed.csv.gz` (14.1.B),
   `master_units.csv.gz` (master data).
3. Build `data/derived/db.duckdb` with `pipeline/prep_out.py`, `master_cap.py`, `prep_gen.py`, `build_avail.py`.
4. Build the analysis dataset (`analysis_dataset.parquet`), the unit-hour arrays (`G.npy`, `U.npy`, `umap.parquet`),
   the chain database (`chain.duckdb`), and the first-version capacities (`fv_caps.parquet`). These steps are preserved as
   recorded cells of `notebooks/analysis_full_history.ipynb` (code cells counted from 0): unit-hour arrays 14;
   first versions and event table 1–6 and 52; features and dispatch proxy 110–118; time-indexed links and chain labels
   155–161; as-of realized shares 162–169; generation-supported labels, capacity audit, and history features 170–172;
   main models, logistic regression, and climatology 173–174; previous-year capacity columns 192–194.
   They have not yet been refactored into standalone scripts.

**Final results from the analysis dataset.** Set `OUTAGE_CACHE`, `OUTAGE_SRC_DB`, and `OUTAGE_OUT` (see
`final/config.py`) and run `python -m final.run_all` or the notebook `notebooks/reproduce_final_results.ipynb`. The stages
assert that the canonical functions reproduce the stored labels, rerun the truncated-data invariance test, refit the main
models with canonical row order and compare them with the stored predictions, and regenerate the headline, ablation,
leave-one-country-out, and capacity-sensitivity tables. The log of a complete run in a fresh process in the study's analysis environment is in `results/reproduced/run_log.txt`; it starts from the analysis dataset, not from the raw extracts.

Key settings: train on messages published before 2022, validate on 2021 for early stopping, test on 2022–2025;
HistGradientBoosting (learning rate 0.05, 63 leaves, minimum leaf 20, native categorical features, random_state 0);
rows ordered by publication time and message identifier; unit-cluster bootstrap (500 replicates for paired AUC
differences and headline intervals, 300 for leave-one-country-out); permutation SHAP with 100 training messages as
background and 500 evaluations per explained message.

## Data availability and terms

All inputs are public ENTSO-E Transparency Platform data under Regulation (EU) No 543/2013,
available to registered users and subject to ENTSO-E's terms and conditions; they are not
redistributed here. No personal or confidential data were used.

## License and citation

Code, tables, and figures: MIT License (see `LICENSE`). Please cite the article and this
repository (see `CITATION.cff`).
