from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from .ncbi import ncbi_get, safe_int


def pubmed_search(query: str, retmax: int = 20, include_abstract: bool = False) -> dict[str, Any]:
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

    abstracts: dict[str, str] = {}
    if include_abstract and pmids:
        efetch_xml = ncbi_get(
            "efetch.fcgi",
            {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            },
        )
        fetch_root = ET.fromstring(efetch_xml)
        for article in fetch_root.findall(".//PubmedArticle"):
            pmid = article.findtext(".//PMID") or ""
            abstract_texts = [
                elem.text.strip()
                for elem in article.findall(".//Abstract/AbstractText")
                if elem.text and elem.text.strip()
            ]
            abstracts[pmid] = " ".join(abstract_texts)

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
                    "abstract": abstracts.get(pmid, ""),
                }
            )

    return {"count": count, "results": items}
