from __future__ import annotations

import unittest

from alsfinder.geo import (
    _extract_platforms,
    geo_download_url,
    geo_family_soft_url,
    parse_geo_family_soft_samples,
    parse_geo_series_quick_text,
)


class GeoParsingTests(unittest.TestCase):
    def test_geo_download_url_builds_download_page_link(self) -> None:
        self.assertEqual(
            geo_download_url("GSE299859"),
            "https://www.ncbi.nlm.nih.gov/geo/download/?acc=GSE299859",
        )

    def test_geo_family_soft_url_builds_expected_path(self) -> None:
        self.assertEqual(
            geo_family_soft_url("GSE299859"),
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE299nnn/GSE299859/soft/GSE299859_family.soft.gz",
        )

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
        self.assertEqual(
            row["download_url"],
            "https://www.ncbi.nlm.nih.gov/geo/download/?acc=GSE999999",
        )

    def test_parse_geo_family_soft_samples_extracts_sample_metadata(self) -> None:
        text = """^DATABASE = GeoMiame
^SERIES = GSE999999
^SAMPLE = GSM1
!Sample_title = control-1
!Sample_geo_accession = GSM1
!Sample_source_name_ch1 = brain
!Sample_organism_ch1 = Homo sapiens
!Sample_characteristics_ch1 = tissue: brain
!Sample_characteristics_ch1 = cell type: motor neuron
!Sample_molecule_ch1 = total RNA
!Sample_description = Library name: sample1
!Sample_platform_id = GPL16791
!Sample_library_source = transcriptomic
!Sample_library_strategy = RNA-Seq
!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN1
!Sample_relation = SRA: https://www.ncbi.nlm.nih.gov/sra?term=SRX1
!Sample_supplementary_file_1 = NONE
^SAMPLE = GSM2
!Sample_title = als-1
!Sample_geo_accession = GSM2
!Sample_source_name_ch1 = brain
!Sample_organism_ch1 = Homo sapiens
!Sample_characteristics_ch1 = tissue: brain
!Sample_characteristics_ch1 = disease: ALS
!Sample_platform_id = GPL16791
!Sample_library_strategy = RNA-Seq
"""
        samples = parse_geo_family_soft_samples("GSE999999", text)
        self.assertEqual(len(samples), 2)
        self.assertEqual(samples[0]["sample_accession"], "GSM1")
        self.assertEqual(samples[0]["series_accession"], "GSE999999")
        self.assertEqual(samples[0]["characteristics"], "tissue: brain | cell type: motor neuron")
        self.assertEqual(samples[0]["biosample_url"], "https://www.ncbi.nlm.nih.gov/biosample/SAMN1")
        self.assertEqual(samples[0]["sra_url"], "https://www.ncbi.nlm.nih.gov/sra?term=SRX1")
        self.assertEqual(samples[1]["sample_accession"], "GSM2")
        self.assertEqual(samples[1]["library_strategy"], "RNA-Seq")


if __name__ == "__main__":
    unittest.main()
