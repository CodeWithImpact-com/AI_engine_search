# ALS Literature and Dataset Finder

This project builds a small research assistant for ALS discovery.

It starts with three deterministic capabilities:

1. Search PubMed for relevant papers.
2. Search GEO DataSets metadata for relevant public datasets.
3. Build a local feature index so the app can answer whether a dataset likely contains a gene or identifier such as `SOD1` or `TARDBP`.
4. Extract GSM-level sample metadata from GEO family SOFT files for local filtering.

## Why this structure

The main product value is not a chat interface. The value is reliable retrieval.

This scaffold keeps indexing and serving separate:

- `build_inventory.py` refreshes the local metadata catalogue.
- `build_inventory.py` also extracts sample-level GEO metadata into a local table.
- `build_feature_index.py` builds a feature-to-dataset map from GPL platform annotations.
- `app.py` only reads the local database and calls live search endpoints when requested.

## Project layout

```text
als_finder/
  app.py
  build_inventory.py
  build_feature_index.py
  requirements.txt
  README.md
  PROJECT_PLAN.md
  ARCHITECTURE_NOTES.md
  alsfinder/
    __init__.py
    config.py
    db.py
    geo.py
    gpl.py
    ncbi.py
    pubmed.py
```

## Setup

```powershell
cd c:\Users\scala\OneDrive\Desktop\CodewithImpact\Code\als_finder
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

Build the local metadata inventory:

```powershell
python build_inventory.py
```

Build the feature index from GPL platform annotations:

```powershell
python build_feature_index.py
```

Start the app:

```powershell
streamlit run app.py
```

## Current scope

This version is intentionally conservative:

- PubMed live search
- GEO `gds` metadata search
- GEO `gsm` sample metadata extraction from family SOFT files
- GPL-based feature extraction for microarray-oriented platform annotations

## Known limitations

- `gds` is cleaner but narrower than `gse`; expect to add `gse` support later.
- Feature-level indexing is strongest for microarray platforms and weaker for RNA-seq.
- GEO metadata fields are inconsistent, so raw metadata is stored for later refinement.

## Suggested next steps

1. Add identifier normalization and aliases.
2. Add `gse` inventory support when `gds` coverage is too sparse.
3. Add tests for GEO parsing and feature extraction.
4. Add an LLM explanation layer only after deterministic retrieval is stable.
