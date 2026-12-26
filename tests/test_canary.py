import os
import unittest

from cjk_glyph_guard.canary import (
    CANARY_NOTES,
    CANARY_TEXT,
    compare_canary,
    pillow_available,
)

SC_OTF = os.path.expanduser("~/workspace/fonts/NotoSansCJKSC-Regular.otf")
SYSTEM_TTC = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


class CanaryConstantTests(unittest.TestCase):
    def test_canary_text(self):
        self.assertEqual(CANARY_TEXT, "直真避过这画复")
        for char in CANARY_TEXT:
            self.assertIn(char, CANARY_NOTES)


@unittest.skipUnless(pillow_available(), "Pillow not installed")
@unittest.skipUnless(os.path.exists(SC_OTF), "local SC OTF not present")
class CanaryRenderTests(unittest.TestCase):
    def test_same_font_zero_diff(self):
        result = compare_canary(SC_OTF, SC_OTF)
        self.assertTrue(result.identical)
        self.assertEqual(result.differing_pixels, 0)
        self.assertEqual(result.ratio, 0.0)

    @unittest.skipUnless(os.path.exists(SYSTEM_TTC), "system TTC not present")
    def test_sc_vs_jp_differs(self):
        result = compare_canary(SC_OTF, SYSTEM_TTC, index_b=0)
        self.assertFalse(result.identical)
        self.assertGreater(result.differing_pixels, 0)
        self.assertGreater(result.ratio, 0.0)
        self.assertLess(result.ratio, 1.0)

    @unittest.skipUnless(os.path.exists(SYSTEM_TTC), "system TTC not present")
    def test_ttc_sc_index_matches_sc_otf_closely(self):
        # Same typeface family/weight via two routes should be far more
        # similar to each other than either is to the JP face. (Not
        # asserted identical: font versions may differ.)
        jp = compare_canary(SC_OTF, SYSTEM_TTC, index_b=0)
        sc = compare_canary(SC_OTF, SYSTEM_TTC, index_b=2)
        self.assertLess(sc.differing_pixels, jp.differing_pixels)


if __name__ == "__main__":
    unittest.main()
