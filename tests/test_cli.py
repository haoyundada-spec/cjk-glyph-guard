import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from cjk_glyph_guard.cli import main

from font_factory import build_ttc, noto_names

GOOD_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8">
<style>body { font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif; }</style>
</head><body>中文</body></html>
"""

BAD_HTML = """<!DOCTYPE html>
<html>
<head><meta charset="utf-8">
<style>body { font-family: "Noto Sans SC", "Hiragino Sans", sans-serif; }</style>
</head><body>中文</body></html>
"""


def run_cli(argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content, mode="w"):
        path = self.dir / name
        if mode == "wb":
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return str(path)

    def test_check_html_good_exit_0(self):
        path = self.write("good.html", GOOD_HTML)
        code, out, _ = run_cli(["check-html", path])
        self.assertEqual(code, 0)
        self.assertIn("ok", out)

    def test_check_html_bad_exit_1(self):
        path = self.write("bad.html", BAD_HTML)
        code, out, _ = run_cli(["check-html", path])
        self.assertEqual(code, 1)
        self.assertIn("missing-lang", out)
        self.assertIn("bogus-family", out)
        self.assertIn("stack-order", out)

    def test_check_html_missing_file_exit_2(self):
        code, _, err = run_cli(["check-html", str(self.dir / "nope.html")])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_check_html_json(self):
        path = self.write("bad.html", BAD_HTML)
        code, out, _ = run_cli(["check-html", "--json", path])
        self.assertEqual(code, 1)
        findings = json.loads(out)
        self.assertTrue(findings)
        self.assertEqual(
            {f["code"] for f in findings},
            {"missing-lang", "bogus-family", "stack-order"},
        )

    def test_fonts_ttc_trap_exit_1(self):
        data = build_ttc([noto_names(r) for r in ("JP", "KR", "SC", "TC")])
        path = self.write("NotoSansCJK-Regular.ttc", data, mode="wb")
        code, out, _ = run_cli(["fonts", path])
        self.assertEqual(code, 1)
        self.assertIn("[0] JP", out)
        self.assertIn("[2] SC", out)
        self.assertIn("index=2", out)

    def test_fonts_sc_exit_0(self):
        data = build_ttc([noto_names("SC")])
        path = self.write("sc.ttc", data, mode="wb")
        code, out, _ = run_cli(["fonts", path])
        self.assertEqual(code, 0)
        self.assertIn("ok", out)

    def test_fonts_json(self):
        data = build_ttc([noto_names(r) for r in ("JP", "SC")])
        path = self.write("x.ttc", data, mode="wb")
        code, out, _ = run_cli(["fonts", "--json", path])
        self.assertEqual(code, 1)
        reports = json.loads(out)
        self.assertEqual(reports[0]["default_variant"], "JP")
        self.assertEqual(reports[0]["sc_index"], 1)
        self.assertEqual(len(reports[0]["faces"]), 2)

    def test_fonts_missing_file_exit_2(self):
        code, _, err = run_cli(["fonts", str(self.dir / "nope.ttc")])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_fonts_garbage_exit_2(self):
        path = self.write("junk.ttf", b"not a font, just some bytes....", mode="wb")
        code, _, _ = run_cli(["fonts", path])
        self.assertEqual(code, 2)


SC_OTF = os.path.expanduser("~/workspace/fonts/NotoSansCJKSC-Regular.otf")
SYSTEM_TTC = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def _pillow():
    try:
        import PIL  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_pillow(), "Pillow not installed")
@unittest.skipUnless(os.path.exists(SC_OTF), "local SC OTF not present")
class CanaryCliTests(unittest.TestCase):
    def test_same_font_identical_exit_1(self):
        code, out, _ = run_cli(
            ["canary", "--font-a", SC_OTF, "--font-b", SC_OTF]
        )
        self.assertEqual(code, 1)
        self.assertIn("identical", out)

    @unittest.skipUnless(os.path.exists(SYSTEM_TTC), "system TTC not present")
    def test_sc_vs_jp_different_exit_0(self):
        code, out, _ = run_cli(
            [
                "canary",
                "--font-a", SC_OTF,
                "--font-b", SYSTEM_TTC,
                "--index-b", "0",
            ]
        )
        self.assertEqual(code, 0)
        self.assertIn("different", out)


if __name__ == "__main__":
    unittest.main()
