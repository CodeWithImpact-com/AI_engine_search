from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from alsfinder.db import connect
from alsfinder.geo import geo_download_url, geo_gds_search
from alsfinder.llm import summarize_paper_with_source
from alsfinder.pubmed import pubmed_search


DB_PATH = "inventory.sqlite"
DOWNLOADS_DIR = Path("downloads") / "selected_geo"


def _with_geo_download_link(dataframe: pd.DataFrame) -> pd.DataFrame:
    if "accession" not in dataframe.columns:
        return dataframe

    output = dataframe.copy()
    output["download_url"] = output["accession"].map(lambda value: geo_download_url(str(value)))
    return output


def _series_matrix_url(accession: str) -> str:
    numeric = "".join(char for char in accession if char.isdigit())
    if len(numeric) < 3:
        return ""
    prefix = f"GSE{numeric[:-3]}nnn"
    return f"https://ftp.ncbi.nlm.nih.gov/geo/series/{prefix}/{accession}/matrix/{accession}_series_matrix.txt.gz"


def _parse_supplementary_urls(raw_json: str) -> list[str]:
    try:
        fields = json.loads(raw_json) if raw_json else {}
    except Exception:
        return []

    urls: list[str] = []
    for key, value in fields.items():
        if not key.startswith("supplementary_file"):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            text = str(item).strip()
            if text and text != "NONE":
                urls.append(text)
    return sorted(dict.fromkeys(urls))


def _processed_file_urls(accession: str, raw_json: str) -> list[str]:
    urls: list[str] = []
    matrix_url = _series_matrix_url(accession)
    if matrix_url:
        urls.append(matrix_url)
    urls.extend(_parse_supplementary_urls(raw_json))
    return sorted(dict.fromkeys(urls))


def _file_format_label(file_name: str) -> str:
    lower_name = file_name.lower()
    suffixes = Path(lower_name).suffixes
    if not suffixes:
        return "unknown"
    if suffixes[-1] == ".gz" and len(suffixes) > 1:
        return suffixes[-2][1:].upper()
    return suffixes[-1][1:].upper()


def _compression_label(file_name: str) -> str:
    lower_name = file_name.lower()
    return "GZ" if lower_name.endswith(".gz") else "none"


@st.cache_data(show_spinner=False)
def _remote_file_size_bytes(url: str) -> int | None:
    try:
        response = requests.head(url, allow_redirects=True, timeout=30)
        response.raise_for_status()
        content_length = response.headers.get("Content-Length")
        return int(content_length) if content_length else None
    except Exception:
        return None


def _format_file_size(size_bytes: int | None) -> str:
    if size_bytes is None:
        return "unknown"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


def _build_processed_file_manifest(dataset_df: pd.DataFrame, include_size: bool = False) -> pd.DataFrame:
    manifest_rows: list[dict[str, str | int | None]] = []
    for row in dataset_df.itertuples(index=False):
        for url in _processed_file_urls(str(row.accession), str(row.raw_json or "")):
            file_name = url.rsplit("/", 1)[-1] or f"{row.accession}.dat"
            size_bytes = _remote_file_size_bytes(url) if include_size else None
            manifest_rows.append(
                {
                    "accession": str(row.accession),
                    "file": file_name,
                    "file_format": _file_format_label(file_name),
                    "compression": _compression_label(file_name),
                    "size": _format_file_size(size_bytes),
                    "size_bytes": size_bytes,
                    "url": url,
                }
            )

    return pd.DataFrame(manifest_rows)


def _load_dataset_choices() -> list[tuple[str, str]]:
    try:
        connection = connect(DB_PATH)
        rows = connection.execute(
            """
            SELECT accession, COALESCE(title, '')
            FROM datasets
            ORDER BY accession
            """
        ).fetchall()
        return [(str(accession), str(title)) for accession, title in rows]
    except Exception:
        return []
    finally:
        if "connection" in locals():
            connection.close()


def _selected_accessions_control(key_suffix: str) -> list[str]:
    dataset_choices = _load_dataset_choices()
    options = [accession for accession, _ in dataset_choices]
    format_map = {accession: f"{accession} | {title}" if title else accession for accession, title in dataset_choices}

    selected = st.multiselect(
        "Selected datasets",
        options=options,
        default=st.session_state.get("selected_accessions", []),
        format_func=lambda accession: format_map.get(accession, accession),
        help="Pick one or more local GEO studies to summarize or download.",
        key=f"selected_accessions_control_{key_suffix}",
    )
    st.session_state["selected_accessions"] = selected
    return selected


def _load_selected_dataset_summary(accessions: list[str]) -> pd.DataFrame:
    if not accessions:
        return pd.DataFrame()

    placeholders = ",".join(["?"] * len(accessions))
    connection = connect(DB_PATH)
    try:
        query = f"""
        SELECT accession, title, organism, study_type, n_samples, platforms, pubdate, url, raw_json
        FROM datasets
        WHERE accession IN ({placeholders})
        ORDER BY accession
        """
        dataset_df = pd.read_sql_query(query, connection, params=tuple(accessions))
    finally:
        connection.close()

    if dataset_df.empty:
        return dataset_df

    dataset_df["download_url"] = dataset_df["accession"].map(geo_download_url)
    dataset_df["processed_files"] = dataset_df.apply(
        lambda row: len(_processed_file_urls(str(row["accession"]), str(row["raw_json"] or ""))),
        axis=1,
    )
    dataset_df["series_matrix_url"] = dataset_df["accession"].map(_series_matrix_url)
    dataset_df["supplementary_urls"] = dataset_df["raw_json"].map(lambda raw: "\n".join(_parse_supplementary_urls(raw)))
    return dataset_df


def _load_selected_sample_summary(accessions: list[str]) -> pd.DataFrame:
    if not accessions:
        return pd.DataFrame()

    placeholders = ",".join(["?"] * len(accessions))
    connection = connect(DB_PATH)
    try:
        sample_df = pd.read_sql_query(
            f"""
            SELECT series_accession, COUNT(*) AS sample_count,
                   GROUP_CONCAT(DISTINCT organism) AS organisms,
                   GROUP_CONCAT(DISTINCT platform_acc) AS platforms,
                   GROUP_CONCAT(DISTINCT library_strategy) AS library_strategies,
                   GROUP_CONCAT(DISTINCT source_name) AS source_names
            FROM samples
            WHERE series_accession IN ({placeholders})
            GROUP BY series_accession
            ORDER BY series_accession
            """,
            connection,
            params=tuple(accessions),
        )
    finally:
        connection.close()

    return sample_df


def _download_processed_files(manifest_df: pd.DataFrame) -> list[dict[str, str]]:
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, str]] = []

    if manifest_df.empty:
        return results

    for row in manifest_df.itertuples(index=False):
        accession = str(row.accession)
        dataset_dir = DOWNLOADS_DIR / accession
        dataset_dir.mkdir(parents=True, exist_ok=True)

        file_name = str(row.file)
        file_format = str(row.file_format)
        compression = str(row.compression)
        target = dataset_dir / file_name
        try:
            response = requests.get(str(row.url), timeout=120)
            response.raise_for_status()
            target.write_bytes(response.content)
            results.append(
                {
                    "accession": accession,
                    "status": "downloaded",
                    "file": file_name,
                    "file_format": file_format,
                    "compression": compression,
                    "size": str(row.size),
                    "detail": str(target),
                }
            )
        except Exception as exc:
            results.append(
                {
                    "accession": accession,
                    "status": "failed",
                    "file": file_name,
                    "file_format": file_format,
                    "compression": compression,
                    "size": str(row.size),
                    "detail": str(exc),
                }
            )

    return results


st.set_page_config(page_title="ALS Literature and Dataset Finder", layout="wide")
st.title("ALS Literature and Dataset Finder")
st.caption(
    "Search PubMed papers, GEO study metadata, GSM sample metadata, and a local feature index. "
    "Use study metadata to understand what a study is about, and sample metadata to check what was actually measured in each sample."
)
st.caption("Powered by Code with Impact")

with st.expander("How to use this dashboard"):
    st.markdown(
        """
        - `PubMed` helps you find relevant papers.
        - `GEO DataSets` shows study-level metadata such as title, organism, study type, and sample count.
        - `Feature-level search` is still experimental and should be treated as a rough preview only.

        A simple rule of thumb:

        - Study metadata answers: `What is this study about?`
        - Sample metadata answers: `What exactly is each sample?`

        Data source guide:

        - `PubMed` and `GEO DataSets` are live web searches. When you click those buttons, the app queries NCBI/GEO online.
        - `Summary`, `Download`, and `Feature-level search` read from the local database built earlier on this machine.
        - The local sections are faster, but they only reflect what has already been downloaded into the local inventory.
        """
    )

query = st.text_input("Enter a research query", value="SOD1 TARDBP TDP-43")

search_tab, features_tab, summary_tab, download_tab = st.tabs(
    ["Search", "Feature Search", "Summary", "Download"]
)

with search_tab:
    st.subheader("PubMed")
    st.caption("Use PubMed first to see the literature landscape for your query.")
    if st.button("Search PubMed", type="primary"):
        pub_query = f'({query}) AND ("amyotrophic lateral sclerosis"[Title/Abstract] OR ALS[Title/Abstract])'
        response = pubmed_search(pub_query, retmax=25, include_abstract=True)
        st.session_state["pubmed_results"] = pd.DataFrame(response["results"])
        st.session_state["pubmed_count"] = response["count"]

    pubmed_df = st.session_state.get("pubmed_results", pd.DataFrame())
    if not pubmed_df.empty:
        st.write(f"Matches: {st.session_state.get('pubmed_count', len(pubmed_df))}")
        st.dataframe(pubmed_df, width="stretch", height=220)

        with st.expander("Generate paper summarisation"):
            titles = [
                f"{item.get('title', 'Untitled')} ({item.get('pmid', '')})"
                for item in pubmed_df.to_dict("records")
            ]
            selected_title = st.selectbox("Select an article to summarise", titles, key="summary_select")
            if st.button("Summarise selected paper", key="summarise_button"):
                selected_index = titles.index(selected_title)
                selected_paper = pubmed_df.to_dict("records")[selected_index]
                abstract = selected_paper.get("abstract", "")
                if not abstract:
                    st.warning("No abstract is available for this article, so summarisation is unavailable.")
                else:
                    summary, source, error = summarize_paper_with_source(
                        str(selected_paper.get("title", "")),
                        str(abstract),
                    )
                    if summary:
                        st.markdown(f"**Summarisation (source: {source})**")
                        st.write(summary)
                        if source == "fallback" and error:
                            st.caption(f"Fallback reason: {error}")
                    else:
                        st.error("Could not generate a summarisation for this paper.")
    else:
        st.info("Run a PubMed search to see matching papers.")

    st.divider()
    st.subheader("GEO DataSets")
    st.caption(
        "Use GEO results to find relevant studies, then drill into the stored sample metadata for a selected accession below."
    )
    if st.button("Search GEO", type="secondary"):
        geo_query = f'({query}) AND ("amyotrophic lateral sclerosis" OR ALS)'
        response = geo_gds_search(geo_query, retmax=50)
        geo_df = pd.DataFrame(response["results"])
        st.session_state["geo_results"] = _with_geo_download_link(geo_df) if not geo_df.empty else geo_df
        st.session_state["geo_count"] = response["count"]

    geo_df = st.session_state.get("geo_results", pd.DataFrame())
    if not geo_df.empty:
        st.write(f"Matches: {st.session_state.get('geo_count', len(geo_df))}")
        display_cols = ["accession", "title", "organism", "study_type", "n_samples", "url", "download_url"]
        available_cols = [col for col in display_cols if col in geo_df.columns]
        st.dataframe(geo_df[available_cols], width="stretch", height=260)
    else:
        st.info("Run a GEO search to see matching studies.")

with features_tab:
    st.subheader("Feature-level search")
    st.warning(
        "Feature search is not ready yet for decision-making. Use it only as an early preview while the dataset and sample workflow is being refined."
    )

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
                output_df = _with_geo_download_link(output_df)
                st.write(f"Matches: {len(output_df)}")
                st.dataframe(output_df, width="stretch")
            else:
                st.info("No feature-level matches found yet.")
        except Exception:
            st.warning("Feature index not found yet. Run `python build_feature_index.py` first.")
        finally:
            if "connection" in locals():
                connection.close()

with summary_tab:
    st.subheader("Summary")
    st.caption(
        "Review selected datasets before downloading them. This tab summarizes the study-level and sample-level information already stored in the local inventory."
    )

    st.markdown("Latest search recap")
    recap_cols = st.columns(2)
    recap_cols[0].metric("PubMed found", int(st.session_state.get("pubmed_count", 0) or 0))
    recap_cols[1].metric("GEO studies found", int(st.session_state.get("geo_count", 0) or 0))

    if "pubmed_count" not in st.session_state and "geo_count" not in st.session_state:
        st.info("Run PubMed and GEO searches in the Search tab to populate this recap.")

    selected_accessions = _selected_accessions_control("summary")

    if not selected_accessions:
        st.info("Select one or more datasets to generate a summary.")
    else:
        dataset_df = _load_selected_dataset_summary(selected_accessions)
        sample_summary_df = _load_selected_sample_summary(selected_accessions)

        if dataset_df.empty:
            st.warning("No local dataset records were found for the selected accessions.")
        else:
            metric_cols = st.columns(4)
            metric_cols[0].metric("Selected studies", len(dataset_df))
            metric_cols[1].metric("Total samples", int(sample_summary_df["sample_count"].sum()) if not sample_summary_df.empty else 0)
            metric_cols[2].metric("Studies with sample metadata", int(sample_summary_df["series_accession"].nunique()))
            metric_cols[3].metric("Processed file URLs", int(dataset_df["processed_files"].sum()))

            st.markdown("Study summary")
            st.dataframe(
                dataset_df[
                    [
                        "accession",
                        "title",
                        "organism",
                        "study_type",
                        "n_samples",
                        "platforms",
                        "pubdate",
                        "download_url",
                        "series_matrix_url",
                        "processed_files",
                    ]
                ],
                width="stretch",
                height=260,
            )

            st.markdown("Sample summary")
            if sample_summary_df.empty:
                st.info("No sample-level metadata is stored for the selected studies yet.")
            else:
                st.dataframe(sample_summary_df, width="stretch", height=220)

            st.markdown("Processed file manifest")
            manifest_df = _build_processed_file_manifest(dataset_df, include_size=False)
            if not manifest_df.empty:
                st.dataframe(
                    manifest_df[["accession", "file", "file_format", "compression", "url"]],
                    width="stretch",
                    height=220,
                )
            else:
                st.info("No processed file URLs were found for the selected studies.")

with download_tab:
    st.subheader("Download")
    st.caption(
        "Download GEO processed files for selected local studies. This basic version downloads series matrix files and listed supplementary GEO files into the local downloads folder."
    )
    selected_accessions = _selected_accessions_control("download")

    if not selected_accessions:
        st.info("Select one or more datasets to enable downloads.")
    else:
        dataset_df = _load_selected_dataset_summary(selected_accessions)
        if dataset_df.empty:
            st.warning("No local dataset records were found for the selected accessions.")
        else:
            preview_df = _build_processed_file_manifest(dataset_df, include_size=True)
            st.write(f"Download target folder: {DOWNLOADS_DIR.resolve()}")
            if not preview_df.empty:
                available_formats = sorted(preview_df["file_format"].dropna().unique().tolist())
                selected_formats = st.multiselect(
                    "File formats to download",
                    options=available_formats,
                    default=available_formats,
                    help="Filter the file list before downloading, for example TXT only.",
                    key="download_file_format_filter",
                )
                available_compression = sorted(preview_df["compression"].dropna().unique().tolist())
                selected_compression = st.multiselect(
                    "Compression",
                    options=available_compression,
                    default=available_compression,
                    help="Optionally restrict downloads to compressed or uncompressed files.",
                    key="download_compression_filter",
                )
                filtered_preview_df = preview_df[
                    preview_df["file_format"].isin(selected_formats)
                    & preview_df["compression"].isin(selected_compression)
                ].reset_index(drop=True)
                if filtered_preview_df.empty:
                    st.info("No files match the current file-type filter.")
                else:
                    st.dataframe(
                        filtered_preview_df[["accession", "file", "file_format", "compression", "size", "url"]],
                        width="stretch",
                        height=220,
                    )
            else:
                st.info("No processed GEO files were identified for the selected studies.")

            if not preview_df.empty and st.button("Download GEO processed files"):
                with st.spinner("Downloading processed GEO files..."):
                    results = _download_processed_files(filtered_preview_df)
                results_df = pd.DataFrame(results)
                if results_df.empty:
                    st.info("No downloadable processed GEO files were found.")
                else:
                    st.dataframe(results_df, width="stretch", height=260)
                    downloaded = int((results_df["status"] == "downloaded").sum())
                    failed = int((results_df["status"] == "failed").sum())
                    st.write(f"Completed with {downloaded} downloads and {failed} failures.")
