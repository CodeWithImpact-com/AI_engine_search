"""
LLM integration for enhanced search features.
Supports two backends:
1. HuggingFace (FREE) - No cost, no API key required, rate-limited but perfect for small teams
2. OpenAI (PAID) - Premium quality, per-token billing, fast and reliable

Choose which one works best for your team size and budget!
"""

from __future__ import annotations

import os
import re
from typing import Optional

HF_IMPORT_ERROR: str = ""
try:
    from huggingface_hub import HfFolder, InferenceClient
    HF_AVAILABLE = True
except Exception as e:
    HfFolder = None  # type: ignore[assignment]
    HF_AVAILABLE = False
    HF_IMPORT_ERROR = str(e)

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


# ============================================================================
# CLIENT INITIALIZATION
# ============================================================================

def get_huggingface_token(token: Optional[str] = None) -> Optional[str]:
    if token:
        return token
    token = os.getenv("HF_TOKEN")
    if token:
        return token
    if HF_AVAILABLE and HfFolder is not None:
        try:
            token = HfFolder.get_token()
            if token:
                return token
        except Exception:
            pass
    return None


def get_huggingface_client(token: Optional[str] = None) -> Optional[InferenceClient]:
    """
    Get HuggingFace Inference client (FREE tier).
    
    Args:
        token: Optional HuggingFace token for higher rate limits
               Also reads HF_TOKEN or local hf auth login if available.
    
    Returns:
        InferenceClient or None if HuggingFace not available or not authenticated
    """
    if not HF_AVAILABLE:
        return None
    
    key = get_huggingface_token(token=token)
    if not key:
        return None

    return InferenceClient(
        model="mistralai/Mistral-7B-Instruct-v0.2",
        token=key
    )


def get_openai_client(api_key: Optional[str] = None) -> Optional[OpenAI]:
    """
    Get OpenAI client (PAID tier).
    
    Args:
        api_key: Optional API key to use (can come from Streamlit secret)
    
    Returns:
        OpenAI client or None if no API key available
    """
    if not OPENAI_AVAILABLE:
        return None
    
    key = api_key or os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    
    return OpenAI(api_key=key)


# ============================================================================
# GENE SYNONYMS
# ============================================================================

def find_gene_synonyms(gene_name: str, provider: str = "huggingface", 
                      hf_token: Optional[str] = None, openai_key: Optional[str] = None) -> Optional[list[str]]:
    """
    Find synonyms and related gene names using AI.
    
    Args:
        gene_name: Gene name or symbol to find synonyms for
        provider: "huggingface" (FREE) or "openai" (PAID)
        hf_token: HuggingFace token (if using HuggingFace)
        openai_key: OpenAI API key (if using OpenAI)
    
    Returns:
        List of synonyms/related names, or None if API unavailable
    """
    if provider == "huggingface":
        return find_gene_synonyms_huggingface(gene_name, hf_token=hf_token)
    elif provider == "openai":
        return find_gene_synonyms_openai(gene_name, api_key=openai_key)
    return None


def find_gene_synonyms_huggingface(gene_name: str, hf_token: Optional[str] = None) -> Optional[list[str]]:
    """HuggingFace free version"""
    client = get_huggingface_client(token=hf_token)
    if not client:
        return None
    
    try:
        prompt = f"""You are a genetics expert. Return ONLY a comma-separated list of gene name synonyms and aliases for '{gene_name}'.
List only the names, no explanations. Maximum 5 synonyms."""
        
        response = client.text_generation(
            prompt,
            max_new_tokens=100,
            temperature=0.0
        )
        
        synonyms_text = response.strip()
        synonyms = [s.strip() for s in synonyms_text.split(",")]
        return [s for s in synonyms if s and len(s) > 1][:5]
    
    except Exception as e:
        print(f"Error finding synonyms (HuggingFace): {e}")
        return None


def find_gene_synonyms_openai(gene_name: str, api_key: Optional[str] = None) -> Optional[list[str]]:
    """OpenAI paid version"""
    client = get_openai_client(api_key)
    if not client:
        return None
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a genetics expert. Return ONLY a comma-separated list of gene name synonyms and aliases."
                },
                {
                    "role": "user",
                    "content": f"What are synonyms and aliases for the gene '{gene_name}'? List only the names, no explanations. Maximum 5."
                }
            ],
            temperature=0,
            max_tokens=100
        )
        
        synonyms_text = response.choices[0].message.content.strip()
        synonyms = [s.strip() for s in synonyms_text.split(",")]
        return [s for s in synonyms if s and len(s) > 1][:5]
    
    except Exception as e:
        print(f"Error finding synonyms (OpenAI): {e}")
        return None


# ============================================================================
# PAPER SUMMARIES
# ============================================================================

def summarise_text(abstract: str) -> str:
    """Fallback summarisation based on the first 1-2 sentences of the abstract."""
    text = abstract.strip()
    if not text:
        return ""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    if len(sentences) >= 2:
        return " ".join(sentences[:2]).strip()
    return text


def normalize_response_text(response: object) -> str:
    if isinstance(response, str):
        return response.strip()
    if hasattr(response, "generated_text"):
        return str(response.generated_text).strip()
    if isinstance(response, dict):
        if "generated_text" in response:
            return str(response["generated_text"]).strip()
        if "text" in response:
            return str(response["text"]).strip()
    if isinstance(response, list) and response:
        if isinstance(response[0], str):
            return response[0].strip()
        if isinstance(response[0], dict) and "generated_text" in response[0]:
            return str(response[0]["generated_text"]).strip()
    return str(response).strip()


def summarize_paper(title: str, abstract: str, provider: str = "auto",
                   hf_token: Optional[str] = None, openai_key: Optional[str] = None) -> Optional[str]:
    """
    Generate a plain-English summarisation of a paper.
    
    Args:
        title: Paper title
        abstract: Paper abstract
        provider: "huggingface", "openai", "local", or "auto"
        hf_token: HuggingFace token (if using HuggingFace)
        openai_key: OpenAI API key (if using OpenAI)
    
    Returns:
        Summarisation or None if no method is available
    """
    if provider == "huggingface":
        return summarize_paper_huggingface(title, abstract, hf_token=hf_token)[0]
    elif provider == "openai":
        return summarize_paper_openai(title, abstract, api_key=openai_key)[0]
    elif provider == "local":
        return summarise_text(abstract)

    if HF_AVAILABLE:
        result, _ = summarize_paper_huggingface(title, abstract, hf_token=hf_token)
        if result:
            return result
    if OPENAI_AVAILABLE:
        result, _ = summarize_paper_openai(title, abstract, api_key=openai_key)
        if result:
            return result
    return summarise_text(abstract)


def summarize_paper_with_source(title: str, abstract: str, provider: str = "auto",
                                hf_token: Optional[str] = None, openai_key: Optional[str] = None) -> tuple[str, str, str]:
    """Return the summary text, the source used, and any error message."""
    if provider == "huggingface":
        result, error = summarize_paper_huggingface(title, abstract, hf_token=hf_token)
        return (result or "", "huggingface" if result else "fallback", error)
    if provider == "openai":
        result, error = summarize_paper_openai(title, abstract, api_key=openai_key)
        return (result or "", "openai" if result else "fallback", error)
    if provider == "local":
        return (summarise_text(abstract), "fallback", "")

    if HF_AVAILABLE:
        result, error = summarize_paper_huggingface(title, abstract, hf_token=hf_token)
        if result:
            return (result, "huggingface", "")
        hf_error = error
    else:
        hf_error = "HuggingFace client unavailable"
    if OPENAI_AVAILABLE:
        result, error = summarize_paper_openai(title, abstract, api_key=openai_key)
        if result:
            return (result, "openai", "")
        return (summarise_text(abstract), "fallback", error or hf_error)
    return (summarise_text(abstract), "fallback", hf_error)


def summarize_paper_huggingface(title: str, abstract: str, hf_token: Optional[str] = None) -> tuple[Optional[str], str]:
    """HuggingFace free version"""
    if not HF_AVAILABLE:
        return None, "huggingface_hub not installed in this app environment"

    client = get_huggingface_client(token=hf_token)
    if not client:
        return None, "HuggingFace client unavailable. HF_TOKEN not found or invalid."
    
    try:
        prompt = f"""Summarise this ALS-related research paper in 1-2 sentences for a non-expert reader.

Title: {title}

Abstract: {abstract}

Summarisation (1-2 sentences only):"""
        
        response = client.text_generation(
            prompt,
            max_new_tokens=150,
            temperature=0.7
        )
        
        return normalize_response_text(response), ""
    
    except Exception as e:
        err = str(e)
        print(f"Error summarizing paper (HuggingFace): {err}")
        return None, err


def summarize_paper_openai(title: str, abstract: str, api_key: Optional[str] = None) -> tuple[Optional[str], str]:
    """OpenAI paid version"""
    client = get_openai_client(api_key)
    if not client:
        return None, "OpenAI client unavailable. OPENAI_API_KEY not found."
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "Summarise this ALS-related research paper in 1-2 sentences for a non-expert reader."
                },
                {
                    "role": "user",
                    "content": f"Title: {title}\n\nAbstract: {abstract}"
                }
            ],
            temperature=0.7,
            max_tokens=150
        )
        
        return normalize_response_text(response.choices[0].message.content), ""
    
    except Exception as e:
        err = str(e)
        print(f"Error summarizing paper (OpenAI): {err}")
        return None, err


# ============================================================================
# QUERY ENHANCEMENT
# ============================================================================

def enhance_search_query(query: str, provider: str = "huggingface",
                        hf_token: Optional[str] = None, openai_key: Optional[str] = None) -> Optional[str]:
    """
    Generate expanded search query with synonyms and related terms.
    
    Args:
        query: Original search query
        provider: "huggingface" (FREE) or "openai" (PAID)
        hf_token: HuggingFace token (if using HuggingFace)
        openai_key: OpenAI API key (if using OpenAI)
    
    Returns:
        Enhanced query string, or original query if API unavailable
    """
    if provider == "huggingface":
        return enhance_search_query_huggingface(query, hf_token=hf_token)
    elif provider == "openai":
        return enhance_search_query_openai(query, api_key=openai_key)
    return None


def enhance_search_query_huggingface(query: str, hf_token: Optional[str] = None) -> Optional[str]:
    """HuggingFace free version"""
    client = get_huggingface_client(token=hf_token)
    if not client:
        return None
    
    try:
        prompt = f"""You are a genetics search expert. Expand this ALS gene search query with synonyms and related terms.
Return ONLY the expanded terms, space-separated, no explanation.

Original query: {query}

Expanded terms:"""
        
        response = client.text_generation(
            prompt,
            max_new_tokens=150,
            temperature=0.0
        )
        
        return response.strip()
    
    except Exception as e:
        print(f"Error enhancing query (HuggingFace): {e}")
        return None


def enhance_search_query_openai(query: str, api_key: Optional[str] = None) -> Optional[str]:
    """OpenAI paid version"""
    client = get_openai_client(api_key)
    if not client:
        return None
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a genetics search expert. Expand the search query with synonyms and related terms. Return as space-separated terms."
                },
                {
                    "role": "user",
                    "content": f"Expand this ALS gene search query: {query}\n\nReturn only the expanded terms, no explanation."
                }
            ],
            temperature=0,
            max_tokens=150
        )
        
        return response.choices[0].message.content.strip()
    
    except Exception as e:
        print(f"Error enhancing query (OpenAI): {e}")
        return None


# ============================================================================
# COST ESTIMATION
# ============================================================================

def estimate_cost(num_searches: int, avg_input_tokens: int = 250, avg_output_tokens: int = 150) -> dict:
    """
    Estimate API costs for a number of searches.
    
    Args:
        num_searches: Number of searches to estimate
        avg_input_tokens: Average input tokens per search
        avg_output_tokens: Average output tokens per search
    
    Returns:
        Dict with cost estimates for both providers
    """
    total_input = num_searches * avg_input_tokens
    total_output = num_searches * avg_output_tokens
    total_tokens = total_input + total_output
    
    return {
        "huggingface": {
            "total_tokens": total_tokens,
            "input_cost": 0.0,
            "output_cost": 0.0,
            "total_cost": 0.0,
            "rate_limit": "5-10 requests/min (free tier) or 50+ with token",
            "speed": "1-3 seconds per request",
            "quality": "Good (Mistral 7B)",
            "best_for": "Small teams, prototyping, zero budget"
        },
        "openai": {
            "total_tokens": total_tokens,
            "input_cost": (total_input / 1_000_000) * 0.15,
            "output_cost": (total_output / 1_000_000) * 0.60,
            "total_cost": ((total_input / 1_000_000) * 0.15) + ((total_output / 1_000_000) * 0.60),
            "rate_limit": "Unlimited (configurable)",
            "speed": "<1 second per request",
            "quality": "Excellent (GPT-4o mini)",
            "best_for": "Production systems, larger teams, mission-critical"
        }
    }
