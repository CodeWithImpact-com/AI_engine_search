from __future__ import annotations

import time
from typing import Any

import requests

from .config import API_KEY, EMAIL, NCBI_BASE, TIMEOUT, TOOL


def ncbi_get(endpoint: str, params: dict[str, Any], throttle_s: float = 0.34) -> str:
    url = f"{NCBI_BASE}/{endpoint}"
    request_params = dict(params)
    request_params["tool"] = TOOL
    if EMAIL:
        request_params["email"] = EMAIL
    if API_KEY:
        request_params["api_key"] = API_KEY

    time.sleep(throttle_s)
    response = requests.get(url, params=request_params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text


def safe_int(value: str | None, default: int = 0) -> int:
    try:
        return int(value) if value is not None else default
    except Exception:
        return default
