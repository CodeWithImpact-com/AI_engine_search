"""
LLM integration for enhanced search features.
Supports two backends:
1. HuggingFace (FREE) - No cost, no API key required, rate-limited but perfect for small teams
2. OpenAI (PAID) - Premium quality, per-token billing, fast and reliable

Choose which one works best for your team size and budget!
"""

from __future__ import annotations

import os
from typing import Optional

try:
    from huggingface_hub import InferenceClient
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


# ============================================================================
# CLIENT INITIALIZATION
# ============================================================================

def get_huggingface_client(token: Optional[str] = None) -> Optional[InferenceClient]:
    """
    Get HuggingFace Inference client (FREE tier).
    
    Args:
        token: Optional HuggingFace token for higher rate limits
               Leave empty for free tier (~5-10 requests/minute)
               With token: ~50 requests/minute
    
    Returns:
        InferenceClient or None if HuggingFace not available
    """
    if not HF_AVAILABLE:
        return None
    
    key = token or os.getenv("HF_TOKEN")
    
    # Using Mistral (good balance of speed/quality for the price)
    return InferenceClient(
        model="mistralai/Mistral-7B-Instruct-v0.2",
        token=key if key else None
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

def summarize_paper(title: str, abstract: str, provider: str = "huggingface",
                   hf_token: Optional[str] = None, openai_key: Optional[str] = None) -> Optional[str]:
    """
    Generate a plain-English summary of a paper.
    
    Args:
        title: Paper title
        abstract: Paper abstract
        provider: "huggingface" (FREE) or "openai" (PAID)
        hf_token: HuggingFace token (if using HuggingFace)
        openai_key: OpenAI API key (if using OpenAI)
    
    Returns:
        Summary or None if API unavailable
    """
    if provider == "huggingface":
        return summarize_paper_huggingface(title, abstract, hf_token=hf_token)
    elif provider == "openai":
        return summarize_paper_openai(title, abstract, api_key=openai_key)
    return None


def summarize_paper_huggingface(title: str, abstract: str, hf_token: Optional[str] = None) -> Optional[str]:
    """HuggingFace free version"""
    client = get_huggingface_client(token=hf_token)
    if not client:
        return None
    
    try:
        prompt = f"""Summarize this ALS-related research paper in 1-2 sentences for a non-expert reader.

Title: {title}

Abstract: {abstract}

Summary (1-2 sentences only):"""
        
        response = client.text_generation(
            prompt,
            max_new_tokens=150,
            temperature=0.7
        )
        
        return response.strip()
    
    except Exception as e:
        print(f"Error summarizing paper (HuggingFace): {e}")
        return None


def summarize_paper_openai(title: str, abstract: str, api_key: Optional[str] = None) -> Optional[str]:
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
                    "content": "Summarize this ALS-related research paper in 1-2 sentences for a non-expert reader."
                },
                {
                    "role": "user",
                    "content": f"Title: {title}\n\nAbstract: {abstract}"
                }
            ],
            temperature=0.7,
            max_tokens=150
        )
        
        return response.choices[0].message.content.strip()
    
    except Exception as e:
        print(f"Error summarizing paper (OpenAI): {e}")
        return None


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
