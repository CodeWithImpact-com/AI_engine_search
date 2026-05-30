from __future__ import annotations

import csv
import difflib
import re
import time
from pathlib import Path
from typing import Iterable, Tuple

import requests


TIMEOUT = 45
GENE_SPLIT_RE = re.compile(r"[;,/\s]+")
TABLE_BEGIN = "!platform_table_begin"
TABLE_END = "!platform_table_end"
CACHE_DIR = Path(__file__).resolve().parent.parent / "cache" / "gpl"

GENE_COLUMN_CANDIDATES = [
    "Gene Symbol",
    "GENE_SYMBOL",
    "Symbol",
    "gene_symbol",
    "Gene",
    "Gene symbol",
    "Gene Symbols",
    "Gene Assignment",
    "Associated Gene Name",
    "Gene Name",
    "Official Gene Symbol",
    "Reporter Symbol",
    "ILMN_Gene",
]

ENSEMBL_COLUMN_CANDIDATES = [
    "Ensembl",
    "ENSEMBL",
    "Ensembl Gene ID",
    "ensembl_gene_id",
    "Ensembl ID",
]

PROBE_COLUMN_CANDIDATES = ["ID", "ID_REF", "Probe Set ID", "probe_id", "ProbeID"]


def gpl_quick_text_url(gpl: str) -> str:
    return f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={gpl}&targ=self&form=text&view=quick"


def fetch_gpl_quick_text(gpl: str, throttle_s: float = 0.5) -> str:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{gpl.upper()}.txt"
    if cache_path.exists():
        return cache_path.read_text(encoding="utf-8", errors="ignore")

    time.sleep(throttle_s)
    response = requests.get(gpl_quick_text_url(gpl), timeout=TIMEOUT)
    response.raise_for_status()
    cache_path.write_text(response.text, encoding="utf-8")
    return response.text


def _find_table_block(lines: list[str]) -> Tuple[int, list[str]]:
    lowered = [line.lower() for line in lines]
    if TABLE_BEGIN in lowered and TABLE_END in lowered:
        start = lowered.index(TABLE_BEGIN) + 1
        end = lowered.index(TABLE_END)
        table = [line for line in lines[start:end] if "\t" in line]
        if table:
            return start, table

    header_idx = -1
    for idx, line in enumerate(lines):
        if "\t" in line:
            lowered = line.lower()
            if ("id" in lowered and "gene" in lowered) or ("gene symbol" in lowered) or ("symbol" in lowered):
                header_idx = idx
                break

    if header_idx == -1:
        for idx, line in enumerate(lines):
            if "\t" in line:
                header_idx = idx
                break

    if header_idx == -1:
        return -1, []

    table = []
    for idx in range(header_idx, len(lines)):
        if not lines[idx].strip():
            break
        if "\t" not in lines[idx]:
            if idx > header_idx + 2:
                break
            continue
        table.append(lines[idx])
    return header_idx, table


def _col_index(headers: list[str], candidates: list[str]) -> int:
    lowered_headers = [header.strip().lower() for header in headers]
    for candidate in candidates:
        lowered_candidate = candidate.lower()
        for idx, header in enumerate(lowered_headers):
            if header == lowered_candidate:
                return idx

    for candidate in candidates:
        lowered_candidate = candidate.lower()
        for idx, header in enumerate(lowered_headers):
            if lowered_candidate in header:
                return idx
    return -1


def _col_indexes(headers: list[str], candidates: list[str]) -> list[int]:
    matches: list[int] = []
    lowered_headers = [header.strip().lower() for header in headers]
    lowered_candidates = [candidate.lower() for candidate in candidates]
    for idx, header in enumerate(lowered_headers):
        if any(header == candidate or candidate in header for candidate in lowered_candidates):
            matches.append(idx)
    return matches


def _parse_table_rows(table: list[str]) -> tuple[list[str], list[list[str]]]:
    parsed_rows = list(csv.reader(table, delimiter="\t"))
    if not parsed_rows:
        return [], []
    return parsed_rows[0], parsed_rows[1:]


def normalize_feature_value(value: str) -> str:
    if not value:
        return ""

    normalized = value.strip().strip('"').strip("'")
    normalized = normalized.upper()
    normalized = re.sub(r"[^A-Z0-9_\-]", "", normalized)
    normalized = normalized.strip("_-")
    return normalized


def _extract_gene_tokens(value: str) -> set[str]:
    tokens: set[str] = set()
    for token in GENE_SPLIT_RE.split(value):
        token = token.strip().strip('"').strip("'")
        if not token:
            continue
        if token in {"---", "NA", "N/A", "null", "NULL"}:
            continue
        normalized = normalize_feature_value(token)
        if not normalized:
            continue
        if 2 <= len(normalized) <= 30 and any(char.isalpha() for char in normalized):
            tokens.add(normalized)
    return tokens


def get_close_feature_matches(query: str, candidates: Iterable[str], n: int = 20, cutoff: float = 0.78) -> list[str]:
    return difflib.get_close_matches(query, list(candidates), n=n, cutoff=cutoff)


def extract_features_from_gpl_text(text: str) -> dict[str, set[str]]:
    lines = text.splitlines()
    _, table = _find_table_block(lines)
    if not table:
        return {}

    header, rows = _parse_table_rows(table)
    if not header:
        return {}

    gene_cols = _col_indexes(header, GENE_COLUMN_CANDIDATES)
    ens_cols = _col_indexes(header, ENSEMBL_COLUMN_CANDIDATES)
    id_col = _col_index(header, PROBE_COLUMN_CANDIDATES)

    output: dict[str, set[str]] = {"gene_symbol": set(), "ensembl": set(), "probe_id": set()}

    for row in rows:
        for gene_col in gene_cols:
            if gene_col >= 0 and gene_col < len(row):
                value = row[gene_col].strip()
                output["gene_symbol"].update(_extract_gene_tokens(value))

        for ens_col in ens_cols:
            if ens_col >= 0 and ens_col < len(row):
                value = row[ens_col].strip()
                if value:
                    for token in GENE_SPLIT_RE.split(value):
                        token = token.strip().strip('"').strip("'")
                        normalized = normalize_feature_value(token)
                        if normalized.startswith("ENS"):
                            output["ensembl"].add(normalized)

        if id_col >= 0 and id_col < len(row):
            value = row[id_col].strip()
            if value and value not in {"---", "NA", "N/A"}:
                normalized = normalize_feature_value(value)
                if normalized:
                    output["probe_id"].add(normalized)

    return {key: value for key, value in output.items() if value}
