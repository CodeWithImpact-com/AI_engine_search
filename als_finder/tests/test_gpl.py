from __future__ import annotations

import unittest

from alsfinder.gpl import extract_features_from_gpl_text


SAMPLE_GPL_TEXT = """# Example GPL quick text
ID\tGene Symbol\tEnsembl Gene ID
1007_s_at\tDDR1 /// MIR4640\tENSG00000077152
1053_at\tRFC2\tENSG00000175899
117_at\tHSPA6;HSPA7\tENSG00000160072
"""


class GplParsingTests(unittest.TestCase):
    def test_extract_features_from_gpl_text(self) -> None:
        features = extract_features_from_gpl_text(SAMPLE_GPL_TEXT)
        self.assertIn("gene_symbol", features)
        self.assertIn("probe_id", features)
        self.assertIn("ensembl", features)
        self.assertIn("RFC2", features["gene_symbol"])
        self.assertIn("1007_s_at", features["probe_id"])
        self.assertIn("ENSG00000077152", features["ensembl"])


if __name__ == "__main__":
    unittest.main()
