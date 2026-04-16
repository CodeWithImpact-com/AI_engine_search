from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from typing import Any

import requests

from .ncbi import ncbi_get, safe_int


GPL_PATTERN = re.compile(r"\bGPL\d+\b", re.IGNORECASE)
SERIES_FIELD_PATTERN = re.compile(r"^!Series_([^=]+) = (.*)$")
GEO_QUICK_URL = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={accession}&targ=self&form=text&view=quick"
ESUMMARY_BATCH_SIZE = 150


def _extract_field_map(docsum: ET.Element) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for item in docsum.findall("./Item"):
        name = item.attrib.get("Name")
        if not name:
            continue
        if item.attrib.get("Type") == "List":
            fields[name] = [child.text for child in item.findall("./Item") if child.text]
        else:
            fields[name] = item.text or ""
    return fields


def _first_available(fields: dict[str, Any], names: list[str], default: str = "") -> Any:
    for name in names:
        value = fields.get(name)
        if value not in (None, "", []):
            return value
    return default


def _collect_text_values(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, list):
        values: list[str] = []
        for item in value:
            values.extend(_collect_text_values(item))
        return values
    return [str(value)]


def _chunked(values: list[str], size: int) -> list[list[str]]:
    return [values[index:index + size] for index in range(0, len(values), size)]


def _extract_platforms(fields: dict[str, Any]) -> str:
    candidates = [
        _first_available(fields, ["GPL", "platform"]),
        _first_available(fields, ["Platforms", "platforms"]),
        _first_available(fields, ["Samples", "ExtRelations", "extrelations"]),
    ]

    matches: list[str] = []
    for candidate in candidates:
        for value in _collect_text_values(candidate):
            matches.extend(GPL_PATTERN.findall(value))

    for value in _collect_text_values(fields):
        matches.extend(GPL_PATTERN.findall(value))

    seen: list[str] = []
    for value in matches:
        value = value.upper()
        if value and value not in seen:
            seen.append(value)
    return ", ".join(seen)


def _append_field(fields: dict[str, Any], key: str, value: str) -> None:
    existing = fields.get(key)
    if existing is None:
        fields[key] = value
    elif isinstance(existing, list):
        existing.append(value)
    else:
        fields[key] = [existing, value]


def _series_field_text(fields: dict[str, Any], key: str, default: str = "") -> str:
    value = fields.get(key, default)
    if isinstance(value, list):
        return "\n".join([str(item) for item in value if item])
    return str(value) if value else default


def fetch_geo_quick_text(accession: str, timeout: int = 45) -> str:
    response = requests.get(GEO_QUICK_URL.format(accession=accession), timeout=timeout)
    response.raise_for_status()
    return response.text


def parse_geo_series_quick_text(accession: str, text: str) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        match = SERIES_FIELD_PATTERN.match(line)
        if not match:
            continue
        key, value = match.groups()
        _append_field(fields, key.strip(), value.strip())

    platforms = _extract_platforms(fields)
    sample_ids = fields.get("sample_id", [])
    sample_count = len(sample_ids) if isinstance(sample_ids, list) else (1 if sample_ids else 0)
    organism = _series_field_text(fields, "sample_organism") or _series_field_text(fields, "platform_organism")
    study_type = _series_field_text(fields, "type")

    return {
        "repo": "GEO_GSE",
        "accession": _series_field_text(fields, "geo_accession", accession) or accession,
        "title": _series_field_text(fields, "title"),
        "summary": _series_field_text(fields, "summary"),
        "organism": organism,
        "study_type": study_type,
        "n_samples": sample_count if sample_count > 0 else None,
        "platforms": platforms,
        "url": f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={accession}",
        "pubdate": _series_field_text(fields, "submission_date"),
        "last_updated": _series_field_text(fields, "last_update_date"),
        "keywords": "",
        "raw_json": json.dumps(fields, ensure_ascii=False),
    }


def geo_gds_search(query: str, retmax: int = 50) -> dict[str, Any]:
    esearch_xml = ncbi_get(
        "esearch.fcgi",
        {
            "db": "gds",
            "term": query,
            "retmode": "xml",
            "retmax": retmax,
            "sort": "relevance",
        },
    )
    root = ET.fromstring(esearch_xml)
    count = safe_int(root.findtext("Count"), 0)
    ids = [element.text for element in root.findall(".//IdList/Id") if element.text]

    items: list[dict[str, Any]] = []
    if ids:
        for id_batch in _chunked(ids, ESUMMARY_BATCH_SIZE):
            esummary_xml = ncbi_get(
                "esummary.fcgi",
                {"db": "gds", "id": ",".join(id_batch), "retmode": "xml"},
            )
            summary_root = ET.fromstring(esummary_xml)

            for docsum in summary_root.findall(".//DocSum"):
                gid = docsum.findtext("./Id") or ""
                fields = _extract_field_map(docsum)

                accession = _first_available(fields, ["Accession"], gid)
                title = _first_available(fields, ["title", "Title"])
                summary = _first_available(fields, ["summary", "Summary"])
                organism = _first_available(fields, ["taxon", "Taxon"])
                study_type = _first_available(fields, ["gdstype", "GdsType"])
                n_samples = safe_int(str(_first_available(fields, ["n_samples", "NSamples"], "0")), 0)
                platforms = _extract_platforms(fields)

                items.append(
                    {
                        "repo": "GEO_GDS",
                        "accession": accession,
                        "title": title,
                        "summary": summary,
                        "organism": organism,
                        "study_type": study_type,
                        "n_samples": n_samples if n_samples > 0 else None,
                        "platforms": platforms,
                        "url": f"https://www.ncbi.nlm.nih.gov/sites/GDSbrowser?acc={accession}",
                        "pubdate": _first_available(fields, ["pdat", "PDAT"]),
                        "last_updated": _first_available(fields, ["updatedate", "UpdateDate"]),
                        "keywords": "",
                        "raw_json": json.dumps(fields, ensure_ascii=False),
                    }
                )

    return {"count": count, "results": items}


def geo_series_search(query: str, retmax: int = 100) -> dict[str, Any]:
    base_response = geo_gds_search(query=query, retmax=max(retmax * 3, retmax))
    series_results: list[dict[str, Any]] = []

    for row in base_response["results"]:
        accession = str(row.get("accession", "")).upper()
        if not accession.startswith("GSE"):
            continue

        try:
            quick_text = fetch_geo_quick_text(accession)
            enriched = parse_geo_series_quick_text(accession, quick_text)
            if not enriched.get("title"):
                enriched["title"] = row.get("title", "")
            if not enriched.get("summary"):
                enriched["summary"] = row.get("summary", "")
            if not enriched.get("organism"):
                enriched["organism"] = row.get("organism", "")
            series_results.append(enriched)
        except Exception:
            fallback = dict(row)
            fallback["repo"] = "GEO_GSE"
            series_results.append(fallback)

        if len(series_results) >= retmax:
            break

    return {"count": len(series_results), "results": series_results}
