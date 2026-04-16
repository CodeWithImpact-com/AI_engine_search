from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from .ncbi import ncbi_get, safe_int


def pubmed_search(query: str, retmax: int = 20) -> dict[str, Any]:
    esearch_xml = ncbi_get(
        "esearch.fcgi",
        {
            "db": "pubmed",
            "term": query,
            "retmode": "xml",
            "retmax": retmax,
            "sort": "relevance",
        },
    )
    root = ET.fromstring(esearch_xml)
    count = safe_int(root.findtext("Count"), 0)
    pmids = [element.text for element in root.findall(".//IdList/Id") if element.text]

    items: list[dict[str, Any]] = []
    if pmids:
        esummary_xml = ncbi_get(
            "esummary.fcgi",
            {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"},
        )
        summary_root = ET.fromstring(esummary_xml)
        for docsum in summary_root.findall(".//DocSum"):
            pmid = docsum.findtext("./Id") or ""
            fields = {}
            for item in docsum.findall("./Item"):
                name = item.attrib.get("Name")
                if name and item.text:
                    fields[name] = item.text
            items.append(
                {
                    "pmid": pmid,
                    "title": fields.get("Title", ""),
                    "source": fields.get("Source", ""),
                    "pubdate": fields.get("PubDate", ""),
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
                }
            )

    return {"count": count, "results": items}
