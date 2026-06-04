"""Tests for manifest module."""

from __future__ import annotations

import unittest

from alsfinder.manifest import (
    classify_file,
    format_file_size,
    infer_file_type,
    create_file_manifest_record,
)


class ManifestTests(unittest.TestCase):
    def test_infer_file_type_matrix(self) -> None:
        self.assertEqual(infer_file_type("expression_matrix.txt"), "matrix")
        self.assertEqual(infer_file_type("data_matrix.csv"), "matrix")

    def test_infer_file_type_supplementary(self) -> None:
        self.assertEqual(infer_file_type("supplementary_file_1.xlsx"), "supplementary")
        self.assertEqual(infer_file_type("supp_table.tsv"), "supplementary")

    def test_infer_file_type_raw_sequencing(self) -> None:
        self.assertEqual(infer_file_type("sample_1.fastq"), "raw_sequencing")
        self.assertEqual(infer_file_type("reads.bam"), "raw_sequencing")

    def test_infer_file_type_metadata(self) -> None:
        self.assertEqual(infer_file_type("metadata.txt"), "metadata")
        self.assertEqual(infer_file_type("sample_metadata.csv"), "metadata")

    def test_infer_file_type_figure(self) -> None:
        self.assertEqual(infer_file_type("figure_1.pdf"), "figure")
        self.assertEqual(infer_file_type("plot.png"), "figure")

    def test_classify_file(self) -> None:
        classifications = classify_file("matrix").split(", ")
        self.assertIn("data", classifications)
        self.assertIn("processed", classifications)

        classifications = classify_file("raw_sequencing").split(", ")
        self.assertIn("data", classifications)
        self.assertIn("raw", classifications)

        classifications = classify_file("figure").split(", ")
        self.assertIn("non_data", classifications)

    def test_format_file_size(self) -> None:
        self.assertEqual(format_file_size(512), "512.0 B")
        self.assertEqual(format_file_size(1024), "1.0 KB")
        self.assertEqual(format_file_size(1024 * 1024), "1.0 MB")
        self.assertEqual(format_file_size(None), "unknown")

    def test_create_file_manifest_record(self) -> None:
        record = create_file_manifest_record(
            repo="GEO",
            accession="GSE12345",
            filename="expression_matrix.txt",
            file_url="https://example.com/file.txt",
            file_size=1024 * 1024,
        )
        self.assertEqual(record["repo"], "GEO")
        self.assertEqual(record["accession"], "GSE12345")
        self.assertEqual(record["filename"], "expression_matrix.txt")
        self.assertEqual(record["file_type"], "matrix")
        self.assertIn("data", record["classification"])
        self.assertIn("processed", record["classification"])


if __name__ == "__main__":
    unittest.main()
