from __future__ import annotations

import unittest

from alsfinder.geo import _extract_platforms, parse_geo_series_quick_text


class GeoParsingTests(unittest.TestCase):
    def test_extract_platforms_prefers_explicit_platform_lists(self) -> None:
        fields = {
            "GPL": ["GPL96", "GPL570"],
            "title": "Example dataset",
        }
        self.assertEqual(_extract_platforms(fields), "GPL96, GPL570")

    def test_extract_platforms_falls_back_to_regex_scan(self) -> None:
        fields = {
            "ExtRelations": ["This study references platform gpl6947 and gpl10558"],
            "summary": "Other metadata",
        }
        self.assertEqual(_extract_platforms(fields), "GPL6947, GPL10558")

    def test_extract_platforms_deduplicates_results(self) -> None:
        fields = {
            "platform": "GPL96",
            "summary": "This summary also mentions GPL96 and GPL570",
        }
        self.assertEqual(_extract_platforms(fields), "GPL96, GPL570")

    def test_parse_geo_series_quick_text_extracts_core_fields(self) -> None:
        text = """^SERIES = GSE999999
!Series_title = Example ALS study
!Series_geo_accession = GSE999999
!Series_summary = A useful summary
!Series_type = Expression profiling by array
!Series_platform_id = GPL570
!Series_platform_id = GPL96
!Series_sample_id = GSM1
!Series_sample_id = GSM2
!Series_sample_organism = Homo sapiens
!Series_submission_date = Jan 01 2020
!Series_last_update_date = Jan 02 2020
"""
        row = parse_geo_series_quick_text("GSE999999", text)
        self.assertEqual(row["repo"], "GEO_GSE")
        self.assertEqual(row["accession"], "GSE999999")
        self.assertEqual(row["platforms"], "GPL570, GPL96")
        self.assertEqual(row["n_samples"], 2)
        self.assertEqual(row["organism"], "Homo sapiens")


if __name__ == "__main__":
    unittest.main()
