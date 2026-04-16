# Architecture Notes

## Recommended shape

The right architecture is:

1. Deterministic indexers and parsers.
2. A local relational inventory.
3. A thin application layer.
4. Optional LLM assistance later.

## Why this is better than starting with an LLM

Biomedical data quality problems are mostly retrieval and normalization problems, not generation problems.

If the index is weak, an LLM will only produce confident but weak answers.

## Data model

The core entities are:

1. `datasets`
2. `platforms`
3. `platform_features`
4. `feature_map`

This supports both inventory-style browsing and feature-driven retrieval.

## Main risks

1. `gds` coverage may be too narrow for ALS research.
2. GEO field names are inconsistent across records.
3. GPL parsing is heuristic and needs validation.
4. Gene aliases and protein naming can create false negatives.

## What to add next

1. A canonical symbol and alias table.
2. Dataset provenance fields for every feature match.
3. Incremental rebuild support.
4. Tests for parser stability.
