# Next Steps

## Priority todo for next session

1. Add a `GPL coverage` report to the Streamlit app.
2. Show these coverage buckets in the dashboard:
   - datasets with no platform
   - datasets with platform but no extracted features
   - datasets with extracted features
3. Add a manual review table for 10 to 15 representative datasets.
4. Inspect the most important cached GPL files in `cache/gpl/` and identify why extraction fails.
5. Add broader identifier extraction support:
   - Entrez Gene
   - RefSeq
   - transcript IDs
   - additional vendor-specific symbol columns
6. Add gene alias normalization so symbols and synonyms map to a canonical name.
7. Explore series matrix and supplementary file parsing for sequencing-heavy studies.
8. Re-test these target genes after extraction improvements:
   - `SOD1`
   - `TARDBP`
   - `C9ORF72`
9. Add a small audit report showing which platforms produce features and which do not.
10. Only after retrieval quality improves, consider optional OpenAI support for:
   - query rewriting
   - result explanation
   - ranking support
11. Build a Python `PROC CONTENTS`-style manifest layer before any large-scale download plan.
12. Record file-level metadata for each dataset:
   - file name
   - source URL
   - file type
   - size if available
   - likely `data` vs `non-data`
   - processed vs raw
13. Use that manifest to decide which datasets deserve deeper download and parsing.

## Practical manual testing plan

1. Pick 10 to 15 datasets from the current 200.
2. Include a mix of:
   - human studies
   - mouse studies
   - array-style studies
   - sequencing-heavy studies
3. For each selected dataset, check:
   - GEO series page
   - linked platform IDs
   - cached GPL file
   - whether gene symbols are present in the annotation table
   - whether useful data is actually in supplementary files instead
4. For at least one dataset in the sample, build a file manifest before downloading anything substantial.
5. Confirm that files are classified correctly:
   - processed matrix
   - supplementary table
   - raw sequencing
   - PDF / figure / non-data

## Important reminder

The current system is now good at inventory building and platform capture.
The weak point is still downstream feature extraction coverage.

The download workflow should stay manifest-first, not download-everything-first.
