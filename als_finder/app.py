from __future__ import annotations

import pandas as pd
import streamlit as st

from alsfinder.db import connect
from alsfinder.geo import geo_gds_search
from alsfinder.pubmed import pubmed_search


DB_PATH = "inventory.sqlite"


st.set_page_config(page_title="ALS Literature and Dataset Finder", layout="wide")
st.title("ALS Literature and Dataset Finder")
st.caption(
    "Search PubMed papers, GEO metadata, and a local feature index. "
    "This version is deterministic first and LLM-free."
)

summary_connection = None
summary_stats: dict[str, int] = {}
try:
    summary_connection = connect(DB_PATH)
    summary_stats = {
        "datasets": summary_connection.execute("SELECT COUNT(*) FROM datasets").fetchone()[0],
        "with_platforms": summary_connection.execute(
            "SELECT COUNT(*) FROM datasets WHERE platforms IS NOT NULL AND LENGTH(TRIM(platforms)) > 0"
        ).fetchone()[0],
        "feature_rows": summary_connection.execute("SELECT COUNT(*) FROM feature_map").fetchone()[0],
        "platforms": summary_connection.execute("SELECT COUNT(*) FROM platforms").fetchone()[0],
    }
except Exception:
    summary_stats = {}
finally:
    if summary_connection is not None:
        summary_connection.close()

if summary_stats:
    metric_cols = st.columns(4)
    metric_cols[0].metric("Datasets", summary_stats["datasets"])
    metric_cols[1].metric("With Platforms", summary_stats["with_platforms"])
    metric_cols[2].metric("Platforms Indexed", summary_stats["platforms"])
    metric_cols[3].metric("Feature Rows", summary_stats["feature_rows"])

    if summary_stats["feature_rows"] == 0:
        st.warning(
            "Feature indexing is still sparse. Live PubMed and GEO metadata search work, but gene-level matching is incomplete."
        )
    else:
        st.info(
            "Feature indexing is active. Results still depend on platform annotation quality and will be stronger for microarray-style GPL records."
        )

query = st.text_input("Enter a research query", value="SOD1 TARDBP TDP-43")

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("PubMed")
    if st.button("Search PubMed", type="primary"):
        pub_query = f'({query}) AND ("amyotrophic lateral sclerosis"[Title/Abstract] OR ALS[Title/Abstract])'
        response = pubmed_search(pub_query, retmax=25)
        st.write(f"Matches: {response['count']}")
        pubmed_df = pd.DataFrame(response["results"])
        if pubmed_df.empty:
            st.info("No papers found for that query.")
        else:
            st.dataframe(pubmed_df, width="stretch")

with right_col:
    st.subheader("GEO DataSets")
    if st.button("Search GEO", type="secondary"):
        geo_query = f'({query}) AND ("amyotrophic lateral sclerosis" OR ALS)'
        response = geo_gds_search(geo_query, retmax=50)
        st.write(f"Matches: {response['count']}")
        geo_df = pd.DataFrame(response["results"])
        if geo_df.empty:
            st.info("No GEO datasets found for that query.")
        else:
            display_cols = ["accession", "title", "organism", "study_type", "n_samples", "url"]
            available_cols = [col for col in display_cols if col in geo_df.columns]
            st.dataframe(geo_df[available_cols], width="stretch")

st.divider()
st.subheader("Local inventory")

try:
    connection = connect(DB_PATH)
    inventory_df = pd.read_sql_query(
        """
        SELECT repo, accession, title, organism, study_type, n_samples, url, pubdate
        FROM datasets
        ORDER BY repo, accession
        LIMIT 500
        """,
        connection,
    )
    st.dataframe(inventory_df, width="stretch", height=320)
    st.caption("Run `python build_inventory.py` whenever you want to refresh the local inventory.")
except Exception:
    st.warning("No local inventory found yet. Run `python build_inventory.py` first.")
finally:
    if "connection" in locals():
        connection.close()

st.divider()
st.subheader("Feature-level search")

feature_terms = st.text_input("Gene or protein identifiers", value="SOD1 TARDBP")
terms = [term.strip().upper() for term in feature_terms.replace(",", " ").split() if term.strip()]

if st.button("Find datasets containing these features"):
    try:
        connection = connect(DB_PATH)
        frames = []
        for term in terms:
            feature_df = pd.read_sql_query(
                """
                SELECT feature, feature_type, repo, accession, platforms
                FROM feature_map
                WHERE feature = ?
                ORDER BY feature_type, accession
                LIMIT 500
                """,
                connection,
                params=(term,),
            )
            if not feature_df.empty:
                feature_df["query_term"] = term
                frames.append(feature_df)

        if frames:
            output_df = pd.concat(frames, ignore_index=True)
            st.write(f"Matches: {len(output_df)}")
            st.dataframe(output_df, width="stretch")
        else:
            st.info("No feature-level matches found yet.")
    except Exception:
        st.warning("Feature index not found yet. Run `python build_feature_index.py` first.")
    finally:
        if "connection" in locals():
            connection.close()
