"""File manifest and PROC CONTENTS-style dataset introspection."""

from __future__ import annotations

import re
from typing import Any


FILE_TYPE_PATTERNS = {
    "matrix": r"\.(txt|tsv|csv|xlsx|xls|mtx)$|matrix|expression.*table|data.*matrix",
    "supplementary": r"suppl|supplement|supp\.",
    "raw_sequencing": r"\.(fastq|fq|bam|cram|sam|fastq\.gz|fq\.gz)$|fastq|raw.*seq|sequence.*data",
    "metadata": r"metadata|phenotype|clinical|sample.*info|manifest",
    "annotation": r"annot|feature.*table|probe.*map|design",
    "figure": r"\.(pdf|png|jpg|jpeg|tif|tiff|gif)$|figure|plot|image",
    "readme": r"readme|description|info\.txt|notes",
    "protocol": r"protocol|methods|procedures",
}

CLASSIFICATION_PATTERNS = {
    "data": [
        "matrix",
        "supplementary",
        "raw_sequencing",
        "metadata",
        "annotation",
    ],
    "non_data": [
        "figure",
        "readme",
        "protocol",
    ],
    "processed": [
        "matrix",
        "supplementary",
    ],
    "raw": [
        "raw_sequencing",
    ],
}


def infer_file_type(filename: str) -> str:
    """Infer file type from filename."""
    if not filename:
        return "unknown"

    lower_name = filename.lower()

    for file_type, pattern in FILE_TYPE_PATTERNS.items():
        if re.search(pattern, lower_name, re.IGNORECASE):
            return file_type

    if "." in filename:
        ext = filename.rsplit(".", 1)[-1].lower()
        return f"file_{ext}"

    return "unknown"


def classify_file(file_type: str) -> str:
    """Classify file as data or non-data, processed or raw."""
    classifications = []

    for classification, types in CLASSIFICATION_PATTERNS.items():
        if file_type in types:
            classifications.append(classification)

    if not classifications:
        classifications.append("unknown")

    return ", ".join(classifications)


def format_file_size(size_bytes: int | None) -> str:
    """Format file size in human-readable format."""
    if size_bytes is None:
        return "unknown"

    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024

    return f"{size_bytes:.1f} PB"


def create_file_manifest_record(
    repo: str,
    accession: str,
    filename: str,
    file_url: str | None = None,
    file_size: int | None = None,
    last_checked: str | None = None,
) -> dict[str, Any]:
    """Create a file manifest record with inferred metadata."""
    file_type = infer_file_type(filename)
    classification = classify_file(file_type)

    return {
        "repo": repo,
        "accession": accession,
        "filename": filename,
        "file_url": file_url,
        "file_type": file_type,
        "file_size": file_size,
        "classification": classification,
        "last_checked": last_checked,
    }


def parse_geo_supplementary_files(geo_json: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract file metadata from GEO dataset JSON (supplementary files)."""
    files = []

    if "supplementary_file" in geo_json:
        supp_files = geo_json.get("supplementary_file", [])
        if isinstance(supp_files, str):
            supp_files = [supp_files]

        for file_info in supp_files:
            if isinstance(file_info, dict):
                filename = file_info.get("filename", file_info.get("name", ""))
                file_url = file_info.get("url", file_info.get("link", ""))
            else:
                filename = str(file_info)
                file_url = None

            if filename:
                files.append(
                    {
                        "filename": filename,
                        "file_url": file_url,
                        "file_size": None,
                    }
                )

    if "series_matrix_file" in geo_json:
        matrix_files = geo_json.get("series_matrix_file", [])
        if isinstance(matrix_files, str):
            matrix_files = [matrix_files]

        for file_info in matrix_files:
            if isinstance(file_info, dict):
                filename = file_info.get("filename", file_info.get("name", ""))
                file_url = file_info.get("url", file_info.get("link", ""))
            else:
                filename = str(file_info)
                file_url = None

            if filename:
                files.append(
                    {
                        "filename": filename,
                        "file_url": file_url,
                        "file_size": None,
                    }
                )

    return files
