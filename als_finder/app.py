from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from alsfinder.db import connect, get_inventory_stats
from alsfinder.geo import geo_gds_search
from alsfinder.llm import HF_AVAILABLE, HF_IMPORT_ERROR, summarize_paper_with_source
from alsfinder.pubmed import pubmed_search


INVENTORY_DB_PATH = "inventory.sqlite"

st.set_page_config(page_title="ALS Literature and Data Search", layout="wide")
st.title("ALS Literature and Data Search")
st.caption("Find relevant PubMed papers and GEO datasets for gene-related ALS research.")


def build_inventory_local(db_path: str) -> bool:
    try:
        import build_inventory

        build_inventory.main()
        return True
    except Exception as exc:
        st.error(f"Failed to build inventory: {exc}")
        return False


def render_inventory_stats(db_path: str) -> None:
    st.subheader("Local inventory stats")
    inventory_path = Path(db_path)
    if not inventory_path.exists():
        st.info("No local inventory file found.")
        if st.button("Build local inventory now"):
            with st.spinner("Building local inventory. This may take several minutes..."):
                if build_inventory_local(db_path):
                    st.success("Inventory build complete. Refreshing app...")
                    st.experimental_rerun()
                else:
                    st.error("Inventory build failed. Check the logs or run `python build_inventory.py` locally.")
        else:
            st.write("Run `python build_inventory.py` locally or press the button to build it here.")
        return

    try:
        with connect(db_path) as connection:
            stats = get_inventory_stats(connection)
    except Exception as exc:
        st.warning(f"Could not read inventory data: {exc}")
        return

    displayed_stats = [
        ("Datasets", stats.get("datasets", 0)),
        ("Platforms", stats.get("platforms", 0)),
        ("Platform features", stats.get("platform_features", 0)),
        ("Feature map rows", stats.get("feature_map", 0)),
        ("Dataset files", stats.get("dataset_files", 0)),
    ]
    displayed_stats = [(label, value) for label, value in displayed_stats if value > 0]

    if not displayed_stats:
        st.info("Local inventory exists but has no records yet.")
        return

    cols = st.columns(len(displayed_stats))
    for col, (label, value) in zip(cols, displayed_stats):
        col.metric(label, f"{value:,}")


def render_inventory_preview(db_path: str, max_rows: int = 8) -> None:
    inventory_path = Path(db_path)
    if not inventory_path.exists():
        return

    try:
        with connect(db_path) as connection:
            df = pd.read_sql_query(
                "SELECT accession, title, organism, study_type, n_samples, platforms "
                "FROM datasets ORDER BY n_samples IS NULL, n_samples DESC, accession LIMIT ?",
                connection,
                params=(max_rows,),
            )
    except Exception:
        return

    if df.empty:
        return

    st.subheader("Local inventory preview")
    df = df.rename(columns={
        "accession": "Accession",
        "title": "Title",
        "organism": "Organism",
        "study_type": "Study Type",
        "n_samples": "# Samples",
        "platforms": "Platforms",
    })
    st.dataframe(df, use_container_width=True)


render_inventory_stats(INVENTORY_DB_PATH)

# ============================================================================
# SIDEBAR: Information and navigation
# ============================================================================
with st.sidebar:
    st.header("Search Dashboard")
    st.markdown(
        """
        Use this app to search NCBI PubMed and GEO directly for ALS-related gene research.
        """
    )
    st.divider()
    st.markdown(
        """
        - Enter gene names, pathways, or ALS-related terms
        - Search PubMed for papers
        - Search GEO for datasets
        """
    )
    st.caption("Use the live search and get a plain-English summarisation for selected papers.")
    retmax = st.number_input(
        "Results to load",
        min_value=5,
        max_value=200,
        value=25,
        step=5,
        help="How many search results to fetch from NCBI for PubMed and GEO.",
    )
    hf_token_set = bool(os.getenv("HF_TOKEN"))
    st.markdown("**HuggingFace status**")
    st.write("HF_TOKEN set in app process:", "Yes" if hf_token_set else "No")
    st.write("huggingface_hub available:", "Yes" if HF_AVAILABLE else "No")
    if not hf_token_set:
        st.caption("If this says No, restart Streamlit from the same shell where you set HF_TOKEN.")
    elif not HF_AVAILABLE:
        st.caption("If this says No, install huggingface-hub in the same Python env used by Streamlit.")
        if HF_IMPORT_ERROR:
            st.caption(f"huggingface_hub import error: {HF_IMPORT_ERROR}")

query = st.text_input(
    "Enter a research query",
    value="",
    placeholder="Try SOD1, TARDBP, TDP-43",
    help="Search for genes, pathways, or ALS-related terms.",
)

if "pubmed_results" not in st.session_state:
    st.session_state.pubmed_results = []
if "pubmed_count" not in st.session_state:
    st.session_state.pubmed_count = 0

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("PubMed")
    if st.button("Search PubMed", type="primary", key="search_pubmed"):
        pub_query = f'({query}) AND ("amyotrophic lateral sclerosis"[Title/Abstract] OR ALS[Title/Abstract])'
        try:
            response = pubmed_search(pub_query, retmax=retmax, include_abstract=True)
            st.session_state.pubmed_results = response["results"]
            st.session_state.pubmed_count = response["count"]
        except requests.exceptions.RequestException:
            st.error(
                "PubMed search failed: could not reach NCBI. Please check your internet connection or NCBI access."
            )
        except Exception as exc:
            st.error(f"PubMed search failed: {exc}")

    loaded_count = len(st.session_state.pubmed_results)
    st.write(f"Showing {loaded_count} of {st.session_state.pubmed_count} matches")
    pubmed_df = pd.DataFrame(st.session_state.pubmed_results)
    if pubmed_df.empty:
        st.info("No papers found for that query.")
    else:
        pubmed_display = pubmed_df.rename(columns={
            "pmid": "PMID",
            "title": "Article Title",
            "source": "Journal/Source",
            "pubdate": "Publication Date",
            "url": "Link"
        })
        st.dataframe(pubmed_display, use_container_width=True)

        with st.expander("Generate paper summarisation"):
            titles = [
                f"{item.get('title', 'Untitled')} ({item.get('pmid', '')})"
                for item in st.session_state.pubmed_results
            ]
            selected_title = st.selectbox("Select an article to summarise", titles, key="summary_select")
            if st.button("Summarise selected paper", key="summarise_button"):
                selected_index = titles.index(selected_title)
                selected_paper = st.session_state.pubmed_results[selected_index]
                abstract = selected_paper.get("abstract", "")
                if not abstract:
                    st.warning("No abstract is available for this article, so summarisation is unavailable.")
                else:
                    summary, source, error = summarize_paper_with_source(
                        selected_paper.get("title", ""),
                        abstract,
                    )
                    if summary:
                        st.markdown(f"**Summarisation (source: {source})**")
                        st.write(summary)
                        if source == "fallback" and error:
                            st.caption(f"Fallback reason: {error}")
                    else:
                        st.error("Could not generate a summarisation for this paper.")

with right_col:
    st.subheader("GEO DataSets")
    if st.button("Search GEO", type="secondary"):
        geo_query = f'({query}) AND ("amyotrophic lateral sclerosis" OR ALS)'
        try:
            response = geo_gds_search(geo_query, retmax=retmax)
            st.write(f"Showing {len(response['results'])} of {response['count']} matches")
            geo_df = pd.DataFrame(response["results"])
            if geo_df.empty:
                st.info("No GEO datasets found for that query.")
            else:
                display_cols = ["accession", "title", "organism", "study_type", "n_samples", "url"]
                available_cols = [col for col in display_cols if col in geo_df.columns]
                geo_display = geo_df[available_cols].rename(columns={
                    "accession": "GEO Accession",
                    "title": "Dataset Title",
                    "organism": "Organism",
                    "study_type": "Study Type",
                    "n_samples": "# Samples",
                    "url": "Link"
                })
                st.dataframe(geo_display, use_container_width=True)
        except requests.exceptions.RequestException:
            st.error(
                "GEO search failed: could not reach NCBI. Please check your internet connection or NCBI access."
            )
        except Exception as exc:
            st.error(f"GEO search failed: {exc}")

render_inventory_preview(INVENTORY_DB_PATH)


