"""Paths. Set the environment variables or edit the defaults.

OUTAGE_CACHE : folder with the analysis dataset and arrays produced by stage 0
               (analysis_dataset.parquet, G.npy, U.npy, umap.parquet, chain.duckdb, fv_caps.parquet)
OUTAGE_SRC_DB: DuckDB database built by pipeline/prep_out.py, master_cap.py, prep_gen.py, build_avail.py
OUTAGE_OUT   : output folder for tables, figures and logs
"""
import os
CACHE = os.environ.get("OUTAGE_CACHE", "data/derived")
SRC_DB = os.environ.get("OUTAGE_SRC_DB", "data/derived/db.duckdb")
OUT = os.environ.get("OUTAGE_OUT", "results/reproduced")
DATASET = os.path.join(CACHE, os.environ.get("OUTAGE_DATASET", "analysis_dataset.parquet"))
CHAIN_DB = os.path.join(CACHE, os.environ.get("OUTAGE_CHAIN_DB", "chain.duckdb"))
os.makedirs(OUT, exist_ok=True)
