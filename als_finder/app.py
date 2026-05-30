from __future__ import annotations

import pandas as pd
import streamlit as st
from difflib import get_close_matches

from alsfinder.db import connect
from alsfinder.geo import geo_gds_search
from alsfinder.gpl import normalize_feature_value
from alsfinder.pubmed import pubmed_search
from alsfinder.llm import (
    find_gene_synonyms,
    summarize_paper,
    enhance_search_query,
    estimate_cost,
)


DB_PATH = "inventory.sqlite"


def normalize_query_term(term: str) -> str:
    return normalize_feature_value(term)


def find_feature_matches(connection: object, term: str) -> pd.DataFrame:
    normalized = normalize_query_term(term)
    if not normalized:
        return pd.DataFrame()

    exact_df = pd.read_sql_query(
        """
        SELECT feature, feature_type, repo, accession, platforms
        FROM feature_map
        WHERE feature = ?
        ORDER BY feature_type, accession
        """,
        connection,
        params=(normalized,),
    )
    if not exact_df.empty:
        return exact_df

    prefix = normalized[:4]
    pattern_df = pd.read_sql_query(
        """
        SELECT DISTINCT feature
        FROM feature_map
        WHERE feature LIKE ? OR feature LIKE ?
        LIMIT 1000
        """,
        connection,
        params=(f"{prefix}%", f"%{normalized}%"),
    )
    candidates = pattern_df["feature"].tolist()
    if not candidates:
        return pd.DataFrame()

    close_matches = get_close_matches(normalized, candidates, n=15, cutoff=0.75)
    if not close_matches:
        return pd.DataFrame()

    query = ",".join(["?" for _ in close_matches])
    fuzzy_df = pd.read_sql_query(
        f"""
        SELECT feature, feature_type, repo, accession, platforms
        FROM feature_map
        WHERE feature IN ({query})
        ORDER BY feature_type, accession
        """,
        connection,
        params=close_matches,
    )
    return fuzzy_df


def get_platform_coverage(connection: object) -> tuple[dict[str, int], pd.DataFrame]:
    stats = {
        "datasets_no_platform": 0,
        "datasets_platform_no_features": 0,
        "datasets_with_features": 0,
        "distinct_gpls": 0,
        "platforms_with_features": 0,
        "platforms_without_features": 0,
    }

    stats["datasets_no_platform"] = connection.execute(
        "SELECT COUNT(*) FROM datasets WHERE platforms IS NULL OR TRIM(platforms) = ''"
    ).fetchone()[0]
    stats["datasets_with_features"] = connection.execute(
        "SELECT COUNT(DISTINCT accession) FROM feature_map"
    ).fetchone()[0]
    stats["datasets_platform_no_features"] = connection.execute(
        "SELECT COUNT(*) FROM datasets WHERE platforms IS NOT NULL AND TRIM(platforms) <> '' AND accession NOT IN (SELECT DISTINCT accession FROM feature_map)"
    ).fetchone()[0]
    stats["distinct_gpls"] = 0
    dataset_platforms = connection.execute(
        "SELECT platforms FROM datasets WHERE platforms IS NOT NULL AND TRIM(platforms) <> ''"
    ).fetchall()
    distinct_gpls = set()
    for (platforms,) in dataset_platforms:
        for value in platforms.split(","):
            value = value.strip().upper()
            if value.startswith("GPL"):
                distinct_gpls.add(value)
    stats["distinct_gpls"] = len(distinct_gpls)

    platform_rows = pd.read_sql_query(
        """
        SELECT p.platform_acc,
               p.title,
               COUNT(pf.feature) AS feature_count,
               COUNT(DISTINCT d.accession) AS dataset_count
        FROM platforms p
        LEFT JOIN platform_features pf ON p.platform_acc = pf.platform_acc
        LEFT JOIN datasets d ON instr(',' || d.platforms || ',', ',' || p.platform_acc || ',') > 0
        GROUP BY p.platform_acc, p.title
        ORDER BY feature_count DESC, dataset_count DESC
        LIMIT 100
        """,
        connection,
    )
    stats["platforms_with_features"] = int((platform_rows["feature_count"] > 0).sum())
    stats["platforms_without_features"] = int((platform_rows["feature_count"] == 0).sum())
    return stats, platform_rows


st.set_page_config(page_title="ALS Literature and Dataset Finder", layout="wide")
st.title("ALS Literature and Dataset Finder")
st.caption(
    "Search PubMed papers, GEO metadata, and a local feature index. "
    "Now with optional AI-powered enhancements (synonyms and summaries)."
)

# ============================================================================
# SIDEBAR: AI Configuration with Provider Selection
# ============================================================================
with st.sidebar:
    st.header("⚙️ AI Features - Choose Your Provider")
    
    # Provider selection
    provider = st.radio(
        "Select AI Backend",
        options=["huggingface", "openai"],
        format_func=lambda x: "🟢 HuggingFace (FREE)" if x == "huggingface" else "🔵 OpenAI (PAID)",
        help="Choose based on your budget and team size"
    )
    
    st.divider()
    
    # Get credentials based on provider
    hf_token = None
    openai_key = None
    
    if provider == "huggingface":
        st.success("✅ HuggingFace - No API key required!")
        hf_token = st.text_input(
            "HuggingFace Token (optional)",
            type="password",
            help="Get from https://huggingface.co/settings/tokens. Increases rate limits 5-10x but not required."
        )
        if hf_token:
            st.caption("📈 Using higher rate limits (~50 req/min)")
        else:
            st.caption("📊 Using free tier (~5-10 req/min)")
    else:
        st.warning("⚠️ OpenAI - Requires paid API key")
        openai_key = st.text_input(
            "OpenAI API Key",
            type="password",
            help="Get from https://platform.openai.com/api-keys. Will be charged per token."
        )
        if openai_key:
            st.success("✅ OpenAI configured - ready to use")
        else:
            st.error("❌ No API key provided - features disabled")
    
    st.divider()
    
    # Cost Calculator - CRYSTAL CLEAR
    st.subheader("💰 Cost Estimator")
    estimated_searches = st.slider(
        "Monthly searches",
        10, 10000, 100, step=10
    )
    
    costs = estimate_cost(estimated_searches)
    
    if provider == "huggingface":
        hf_costs = costs["huggingface"]
        st.metric(
            "Total Monthly Cost",
            f"${hf_costs['total_cost']:.2f}",
            "ALWAYS FREE ✨"
        )
        with st.expander("📊 HuggingFace (Your Selection)"):
            st.markdown(f"""
            ### Cost
            **Total: ${hf_costs['total_cost']:.2f}** (Forever)
            - Input tokens: FREE
            - Output tokens: FREE
            
            ### Performance
            - **Speed:** {hf_costs['speed']}
            - **Quality:** {hf_costs['quality']}
            - **Rate Limit:** {hf_costs['rate_limit']}
            
            ### Perfect For
            - {hf_costs['best_for']}
            
            ### Examples
            - 100 searches/month = **$0.00**
            - 1,000 searches/month = **$0.00**
            - 10,000 searches/month = **$0.00**
            """)
    else:
        openai_costs = costs["openai"]
        st.metric(
            "Total Monthly Cost",
            f"${openai_costs['total_cost']:.3f}",
            f"~{openai_costs['total_cost']/estimated_searches*1000:.2f}¢ per search"
        )
        with st.expander("📊 OpenAI (Your Selection)"):
            st.markdown(f"""
            ### Cost Breakdown
            **Total: ${openai_costs['total_cost']:.3f}** per month
            - Input cost: ${openai_costs['input_cost']:.4f}
            - Output cost: ${openai_costs['output_cost']:.4f}
            - **Per search: ~{openai_costs['total_cost']/estimated_searches*1000:.2f}¢**
            
            ### Performance
            - **Speed:** {openai_costs['speed']}
            - **Quality:** {openai_costs['quality']}
            - **Rate Limit:** {openai_costs['rate_limit']}
            
            ### Perfect For
            - {openai_costs['best_for']}
            
            ### Examples
            - 100 searches/month = **${(100/estimated_searches)*openai_costs['total_cost']:.2f}**
            - 1,000 searches/month = **${(1000/estimated_searches)*openai_costs['total_cost']:.2f}**
            - 10,000 searches/month = **${(10000/estimated_searches)*openai_costs['total_cost']:.2f}**
            """)
    
    st.divider()
    
    # Side-by-side comparison
    st.subheader("🔄 Provider Comparison")
    comp_col1, comp_col2 = st.columns(2)
    
    with comp_col1:
        st.markdown("""
        ### 🟢 HuggingFace
        ✅ **Cost:** $0/month
        ✅ **Users:** 5-20 teams
        ✅ **Speed:** 1-3 sec
        ✅ **Setup:** 2 minutes
        ⚠️ **Quality:** Good
        """)
    
    with comp_col2:
        st.markdown("""
        ### 🔵 OpenAI
        ⚠️ **Cost:** $2-50/month*
        ✅ **Users:** 50-500+ teams
        ✅ **Speed:** <1 second
        ✅ **Setup:** 5 minutes
        ✅ **Quality:** Excellent
        
        *depends on usage
        """)
    
    st.divider()
    
    # FAQ
    st.subheader("❓ Questions")
    with st.expander("When should I use HuggingFace?"):
        st.markdown("""
        ✅ **Use HuggingFace if:**
        - Your team is small (5-20 people)
        - You want zero cost
        - You're prototyping/testing
        - You don't need lightning-fast responses
        - You want no surprises on bills
        """)
    
    with st.expander("When should I use OpenAI?"):
        st.markdown("""
        ✅ **Use OpenAI if:**
        - Your team is large (50+ people)
        - You need best quality (9/10 vs 7/10)
        - You need <1 second responses
        - You can afford $10-50/month
        - This is mission-critical research
        """)
    
    with st.expander("What's a token?"):
        st.markdown("""
        **Tokens** are chunks of text (~4 characters each):
        - "SOD1" = 1 token
        - Full paragraph = 50-100 tokens
        - You pay for input + output tokens
        
        **No tokens used on HuggingFace!**
        """)
    
    with st.expander("Can I switch providers later?"):
        st.markdown("""
        **YES!** 
        - Start with HuggingFace (free)
        - If hitting rate limits → switch to OpenAI
        - Toggle anytime in this sidebar
        - No code changes needed
        """)

# ============================================================================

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

# AI-powered query enhancement
if st.button("🤖 Enhance query with synonyms", type="tertiary", help="Uses AI to expand query with gene synonyms"):
    with st.spinner("Finding gene synonyms..."):
        genes = [q.strip() for q in query.split() if q.strip()]
        all_synonyms = []
        for gene in genes[:3]:  # Limit to 3 genes
            syns = find_gene_synonyms(
                gene, 
                provider=provider,
                hf_token=hf_token,
                openai_key=openai_key
            )
            if syns:
                all_synonyms.extend(syns[:3])
        
        if all_synonyms:
            enhanced = f"{query} {' '.join(all_synonyms)}"
            st.success(f"✅ Enhanced query: {enhanced}")
            st.session_state.enhanced_query = enhanced
        else:
            st.warning("No synonyms found. Using original query.")

# Use enhanced query if available
search_query = st.session_state.get("enhanced_query", query)

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("PubMed")
    if st.button("Search PubMed", type="primary"):
        pub_query = f'({search_query}) AND ("amyotrophic lateral sclerosis"[Title/Abstract] OR ALS[Title/Abstract])'
        response = pubmed_search(pub_query, retmax=25)
        st.write(f"Matches: {response['count']}")
        pubmed_df = pd.DataFrame(response["results"])
        if pubmed_df.empty:
            st.info("No papers found for that query.")
        else:
            # Display results with optional AI summaries
            st.dataframe(pubmed_df, width="stretch")
            
            if "title" in pubmed_df.columns and "abstract" in pubmed_df.columns:
                st.subheader("📄 AI Paper Summaries")
                for idx, row in pubmed_df.head(5).iterrows():
                    with st.expander(f"Summarize: {row['title'][:60]}..."):
                        if st.button(f"Get summary", key=f"summary_{idx}"):
                            with st.spinner("Generating summary..."):
                                summary = summarize_paper(
                                    row.get("title", ""),
                                    row.get("abstract", ""),
                                    provider=provider,
                                    hf_token=hf_token,
                                    openai_key=openai_key
                                )
                                if summary:
                                    st.info(f"**Summary:** {summary}")
                                else:
                                    st.warning("Could not generate summary")

with right_col:
    st.subheader("GEO DataSets")
    if st.button("Search GEO", type="secondary"):
        geo_query = f'({search_query}) AND ("amyotrophic lateral sclerosis" OR ALS)'
        response = geo_gds_search(geo_query, retmax=50)
        st.write(f"Matches: {response['count']}")
        geo_df = pd.DataFrame(response["results"])
        if geo_df.empty:
            st.info("No GEO datasets found for that query.")
        else:
            display_cols = ["accession", "title", "organism", "study_type", "n_samples", "url"]
            available_cols = [col for col in display_cols if col in geo_df.columns]
            st.dataframe(geo_df[available_cols], width="stretch")
            
            # AI summaries for dataset titles
            if "title" in geo_df.columns:
                st.subheader("📊 Dataset Descriptions")
                st.caption("AI-generated plain-English summaries of dataset titles")
                for idx, row in geo_df.head(5).iterrows():
                    with st.expander(f"Describe: {row.get('title', 'Dataset')[:50]}..."):
                        if st.button(f"Get description", key=f"geo_desc_{idx}"):
                            with st.spinner("Generating description..."):
                                desc = summarize_paper(
                                    title=row.get("title", ""),
                                    abstract=f"Study type: {row.get('study_type', '')}. Organism: {row.get('organism', '')}",
                                    provider=provider,
                                    hf_token=hf_token,
                                    openai_key=openai_key
                                )
                                if desc:
                                    st.info(f"**Description:** {desc}")
                                else:
                                    st.warning("Could not generate description")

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

    coverage_stats, platform_rows = get_platform_coverage(connection)
    coverage_cols = st.columns(4)
    coverage_cols[0].metric("No platform", coverage_stats["datasets_no_platform"])
    coverage_cols[1].metric("Platform but no features", coverage_stats["datasets_platform_no_features"])
    coverage_cols[2].metric("Datasets with features", coverage_stats["datasets_with_features"])
    coverage_cols[3].metric("Distinct GPLs", coverage_stats["distinct_gpls"])

    if coverage_stats["datasets_platform_no_features"] > 0:
        st.warning(
            "Some datasets have platforms defined but no extracted features yet. This is a good target for coverage improvement."
        )

    st.subheader("Platform feature coverage")
    if not platform_rows.empty:
        st.dataframe(platform_rows, width="stretch", height=320)
    else:
        st.info("No platform coverage details available. Run `python build_feature_index.py` first.")

except Exception:
    st.warning("No local inventory found yet. Run `python build_inventory.py` first.")
finally:
    if "connection" in locals():
        connection.close()

st.divider()
st.subheader("Feature-level search")

feature_terms = st.text_input("Gene or protein identifiers", value="SOD1 TARDBP")
terms = [term.strip() for term in feature_terms.replace(",", " ").split() if term.strip()]

if st.button("Find datasets containing these features"):
    try:
        connection = connect(DB_PATH)
        frames = []
        for term in terms:
            normalized_term = normalize_query_term(term)
            feature_df = find_feature_matches(connection, normalized_term)
            if not feature_df.empty:
                feature_df["query_term"] = term
                frames.append(feature_df)

        if frames:
            output_df = pd.concat(frames, ignore_index=True)
            st.write(f"Matches: {len(output_df)}")
            st.dataframe(output_df, width="stretch")
            if any(len(normalize_query_term(term)) > 0 for term in terms):
                st.caption(
                    "Search used normalized feature terms and included fuzzy matching when exact feature codes were not found."
                )
        else:
            st.info("No feature-level matches found yet. Try broader identifiers or run `python build_feature_index.py` to update the index.")
    except Exception:
        st.warning("Feature index not found yet. Run `python build_feature_index.py` first.")
    finally:
        if "connection" in locals():
            connection.close()
