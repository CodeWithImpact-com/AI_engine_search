from __future__ import annotations

import unittest

from alsfinder.gpl import extract_features_from_gpl_text, normalize_feature_value


SAMPLE_GPL_TEXT = """# Example GPL quick text
ID	Gene Symbol	Ensembl Gene ID
1007_s_at	DDR1 /// MIR4640	ENSG00000077152
1053_at	RFC2	ENSG00000175899
117_at	HSPA6;HSPA7	ENSG00000160072
"""


class GplParsingTests(unittest.TestCase):
    def test_extract_features_from_gpl_text(self) -> None:
        features = extract_features_from_gpl_text(SAMPLE_GPL_TEXT)
        self.assertIn("gene_symbol", features)
        self.assertIn("probe_id", features)
        self.assertIn("ensembl", features)
        self.assertIn("RFC2", features["gene_symbol"])
        self.assertIn("1007_S_AT", features["probe_id"])
        self.assertIn("ENSG00000077152", features["ensembl"])
        self.assertIn("MIR4640", features["gene_symbol"])
        self.assertIn("HSPA7", features["gene_symbol"])

    def test_normalize_feature_value(self) -> None:
        self.assertEqual(normalize_feature_value(" sod1 "), "SOD1")
        self.assertEqual(normalize_feature_value("C9orf72"), "C9ORF72")
        self.assertEqual(normalize_feature_value("ENSG00000175899"), "ENSG00000175899")
        self.assertEqual(normalize_feature_value(" 1007_s_at "), "1007_S_AT")


if __name__ == "__main__":
    unittest.main()
