# Project Plan

## Goal

Build an ALS-focused discovery tool that links papers, dataset metadata, and measured molecular features.

## Phase 1

Deliver a trustworthy metadata-first product.

Scope:

1. Build a local SQLite inventory.
2. Search PubMed papers.
3. Search GEO DataSets metadata.
4. Show inventory contents in Streamlit.

Success criteria:

1. Inventory refresh works end to end.
2. PubMed search returns ranked papers with titles and links.
3. GEO search returns structured metadata with accessions and URLs.

## Phase 2

Deliver feature-aware discovery.

Scope:

1. Download GPL platform text.
2. Extract gene symbols, Ensembl IDs, and probe IDs when present.
3. Build an inverted feature index.
4. Support queries such as `datasets containing SOD1`.

Success criteria:

1. Feature matches show which dataset matched.
2. Feature matches show the identifier type.
3. Feature matches show which platform produced the match.

## Phase 3

Expand coverage where it matters.

Scope:

1. Add `gse` support if `gds` is too sparse.
2. Add identifier alias normalization.
3. Add better provenance and confidence labels.

## Phase 4

Add optional LLM support.

Scope:

1. Interpret natural language into structured search terms.
2. Summarize why results were retrieved.
3. Never let the LLM replace deterministic retrieval.
