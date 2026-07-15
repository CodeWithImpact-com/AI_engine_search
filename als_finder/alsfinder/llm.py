from __future__ import annotations

import os
import re
from typing import Optional

HF_IMPORT_ERROR: str = ""
try:
    from huggingface_hub import HfFolder, InferenceClient

    HF_AVAILABLE = True
except Exception as exc:
    HfFolder = None  # type: ignore[assignment]
    InferenceClient = None  # type: ignore[assignment]
    HF_AVAILABLE = False
    HF_IMPORT_ERROR = str(exc)

try:
    from openai import OpenAI

    OPENAI_AVAILABLE = True
except Exception:
    OpenAI = None  # type: ignore[assignment]
    OPENAI_AVAILABLE = False


def _get_huggingface_token(token: Optional[str] = None) -> Optional[str]:
    if token:
        return token
    env_token = os.getenv("HF_TOKEN")
    if env_token:
        return env_token
    if HF_AVAILABLE and HfFolder is not None:
        try:
            stored_token = HfFolder.get_token()
            if stored_token:
                return stored_token
        except Exception:
            return None
    return None


def _get_huggingface_client(token: Optional[str] = None) -> Optional[InferenceClient]:
    if not HF_AVAILABLE or InferenceClient is None:
        return None
    hf_token = _get_huggingface_token(token)
    if not hf_token:
        return None
    return InferenceClient(model="mistralai/Mistral-7B-Instruct-v0.2", token=hf_token)


def _get_openai_client(api_key: Optional[str] = None) -> Optional[OpenAI]:
    if not OPENAI_AVAILABLE or OpenAI is None:
        return None
    key = api_key or os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    return OpenAI(api_key=key)


def summarise_text(abstract: str) -> str:
    text = abstract.strip()
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) >= 2:
        return " ".join(sentences[:2]).strip()
    return text


def _normalize_response_text(response: object) -> str:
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
        first = response[0]
        if isinstance(first, str):
            return first.strip()
        if isinstance(first, dict) and "generated_text" in first:
            return str(first["generated_text"]).strip()
    return str(response).strip()


def _summarize_paper_huggingface(title: str, abstract: str, hf_token: Optional[str] = None) -> tuple[Optional[str], str]:
    client = _get_huggingface_client(token=hf_token)
    if not client:
        return None, "HuggingFace client unavailable. HF_TOKEN not found or invalid."
    try:
        prompt = f"""Summarise this ALS-related research paper in 1-2 sentences for a non-expert reader.

Title: {title}

Abstract: {abstract}

Summarisation (1-2 sentences only):"""
        response = client.text_generation(prompt, max_new_tokens=150, temperature=0.7)
        return _normalize_response_text(response), ""
    except Exception as exc:
        return None, str(exc)


def _summarize_paper_openai(title: str, abstract: str, api_key: Optional[str] = None) -> tuple[Optional[str], str]:
    client = _get_openai_client(api_key)
    if not client:
        return None, "OpenAI client unavailable. OPENAI_API_KEY not found."
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "Summarise this ALS-related research paper in 1-2 sentences for a non-expert reader.",
                },
                {"role": "user", "content": f"Title: {title}\n\nAbstract: {abstract}"},
            ],
            temperature=0.7,
            max_tokens=150,
        )
        return _normalize_response_text(response.choices[0].message.content), ""
    except Exception as exc:
        return None, str(exc)


def summarize_paper_with_source(
    title: str,
    abstract: str,
    provider: str = "auto",
    hf_token: Optional[str] = None,
    openai_key: Optional[str] = None,
) -> tuple[str, str, str]:
    if provider == "huggingface":
        result, error = _summarize_paper_huggingface(title, abstract, hf_token=hf_token)
        return (result or "", "huggingface" if result else "fallback", error)
    if provider == "openai":
        result, error = _summarize_paper_openai(title, abstract, api_key=openai_key)
        return (result or "", "openai" if result else "fallback", error)
    if provider == "local":
        return (summarise_text(abstract), "fallback", "")

    if HF_AVAILABLE:
        result, error = _summarize_paper_huggingface(title, abstract, hf_token=hf_token)
        if result:
            return (result, "huggingface", "")
        hf_error = error
    else:
        hf_error = "HuggingFace client unavailable"
    if OPENAI_AVAILABLE:
        result, error = _summarize_paper_openai(title, abstract, api_key=openai_key)
        if result:
            return (result, "openai", "")
        return (summarise_text(abstract), "fallback", error or hf_error)
    return (summarise_text(abstract), "fallback", hf_error)