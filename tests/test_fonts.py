import os
import unittest

from cjk_glyph_guard.fonts import (
    FaceInfo,
    FontParseError,
    analyze_font_bytes,
    analyze_font_file,
    classify_variant,
    font_warnings,
)

from font_factory import build_face, build_ttc, noto_names

SC_OTF = os.path.expanduser("~/workspace/fonts/NotoSansCJKSC-Regular.otf")
SYSTEM_TTC = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


class ClassifyVariantTests(unittest.TestCase):
    def test_cjk_marker_in_family(self):
        self.assertEqual(classify_variant("Noto Sans CJK SC"), "SC")
        self.assertEqual(classify_variant("Noto Sans CJK JP"), "JP")
        self.assertEqual(classify_variant("Noto Serif CJK TC"), "TC")
        self.assertEqual(classify_variant("Noto Sans CJK HK"), "HK")
        self.assertEqual(classify_variant("Noto Sans CJK KR"), "KR")

    def test_cjk_marker_in_postscript_name(self):
        self.assertEqual(classify_variant("NotoSansCJKsc-Regular"), "SC")
        self.assertEqual(classify_variant("NotoSansCJKjp-Bold"), "JP")

    def test_known_families(self):
        self.assertEqual(classify_variant("PingFang SC"), "SC")
        self.assertEqual(classify_variant("Microsoft YaHei"), "SC")
        self.assertEqual(classify_variant("Microsoft YaHei Bold"), "SC")
        self.assertEqual(classify_variant("Microsoft JhengHei"), "TC")
        self.assertEqual(classify_variant("PingFang HK"), "HK")
        self.assertEqual(classify_variant("Hiragino Sans"), "JP")
        self.assertEqual(classify_variant("Yu Gothic"), "JP")
        self.assertEqual(classify_variant("Malgun Gothic"), "KR")

    def test_region_words(self):
        self.assertEqual(classify_variant("Some Font Simplified Chinese"), "SC")
        self.assertEqual(classify_variant("Some Font Japanese"), "JP")

    def test_unknown(self):
        self.assertEqual(classify_variant("DejaVu Sans"), "unknown")
        self.assertEqual(classify_variant("Arial"), "unknown")
        self.assertEqual(classify_variant(""), "unknown")
        self.assertEqual(classify_variant(), "unknown")


class SyntheticFontTests(unittest.TestCase):
    def test_single_sc_face(self):
        report = analyze_font_bytes(build_face(noto_names("SC")))
        self.assertEqual(report.format, "OTF")
        self.assertEqual(len(report.faces), 1)
        face = report.faces[0]
        self.assertEqual(face.family, "Noto Sans CJK SC")
        self.assertEqual(face.postscript_name, "NotoSansCJKsc-Regular")
        self.assertEqual(face.variant, "SC")
        self.assertEqual(report.sc_index, 0)
        self.assertEqual(report.warnings, [])

    def test_single_jp_face_warns(self):
        report = analyze_font_bytes(build_face(noto_names("JP")))
        self.assertEqual(report.default_variant, "JP")
        self.assertIsNone(report.sc_index)
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("not SC", report.warnings[0])

    def test_ttc_default_index_trap(self):
        # Mirrors NotoSansCJK-Regular.ttc: JP, KR, SC, TC.
        data = build_ttc([noto_names(r) for r in ("JP", "KR", "SC", "TC")])
        report = analyze_font_bytes(data)
        self.assertTrue(report.is_collection)
        self.assertEqual([f.variant for f in report.faces], ["JP", "KR", "SC", "TC"])
        self.assertEqual(report.default_variant, "JP")
        self.assertEqual(report.sc_index, 2)
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("silent-fallback trap", report.warnings[0])
        self.assertIn("index=2", report.warnings[0])

    def test_ttc_sc_first_is_clean(self):
        data = build_ttc([noto_names("SC"), noto_names("JP")])
        report = analyze_font_bytes(data)
        self.assertEqual(report.warnings, [])

    def test_ttc_without_sc_warns(self):
        data = build_ttc([noto_names("JP"), noto_names("KR")])
        report = analyze_font_bytes(data)
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("no SC face", report.warnings[0])

    def test_garbage_raises(self):
        with self.assertRaises(FontParseError):
            analyze_font_bytes(b"this is not a font at all........")
        with self.assertRaises(FontParseError):
            analyze_font_bytes(b"tiny")


class FontWarningsTests(unittest.TestCase):
    def face(self, index, variant):
        return FaceInfo(index=index, family=f"Font {variant}", variant=variant)

    def test_collection_jp_default_sc_at_2(self):
        faces = [self.face(0, "JP"), self.face(1, "KR"), self.face(2, "SC")]
        warnings = font_warnings(faces, is_collection=True)
        self.assertEqual(len(warnings), 1)
        self.assertIn("index=2", warnings[0])

    def test_collection_sc_default_no_warning(self):
        faces = [self.face(0, "SC"), self.face(1, "JP")]
        self.assertEqual(font_warnings(faces, is_collection=True), [])

    def test_single_unknown_warns(self):
        warnings = font_warnings([self.face(0, "unknown")], is_collection=False)
        self.assertEqual(len(warnings), 1)
        self.assertIn("could not classify", warnings[0])


@unittest.skipUnless(os.path.exists(SC_OTF), "local SC OTF not present")
class RealScOtfTests(unittest.TestCase):
    def test_sc_otf(self):
        report = analyze_font_file(SC_OTF)
        self.assertEqual(report.default_variant, "SC")
        self.assertEqual(report.sc_index, 0)
        self.assertEqual(report.warnings, [])


@unittest.skipUnless(os.path.exists(SYSTEM_TTC), "system Noto TTC not present")
class RealSystemTtcTests(unittest.TestCase):
    def test_ttc_layout(self):
        report = analyze_font_file(SYSTEM_TTC)
        self.assertTrue(report.is_collection)
        self.assertEqual(report.faces[0].variant, "JP")
        self.assertEqual(report.sc_index, 2)
        self.assertTrue(any("index=2" in w for w in report.warnings))


if __name__ == "__main__":
    unittest.main()
