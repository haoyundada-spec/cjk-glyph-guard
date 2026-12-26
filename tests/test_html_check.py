import unittest

from cjk_glyph_guard.html_check import (
    check_css_text,
    check_font_stack,
    check_html_text,
    parse_font_stack,
)

GOOD_STACK = (
    '"Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", '
    '"Microsoft YaHei", sans-serif'
)


def doc(body_style: str = "", html_attrs: str = 'lang="zh-CN"') -> str:
    style = f"<style>body {{ font-family: {body_style}; }}</style>" if body_style else ""
    return (
        f"<!DOCTYPE html><html {html_attrs}><head><meta charset='utf-8'>"
        f"{style}</head><body>中文</body></html>"
    )


def codes(findings):
    return [f.code for f in findings]


class ParseStackTests(unittest.TestCase):
    def test_quoted_and_unquoted(self):
        self.assertEqual(
            parse_font_stack('"PingFang SC", Microsoft YaHei, sans-serif'),
            ["PingFang SC", "Microsoft YaHei", "sans-serif"],
        )

    def test_single_quotes_and_spacing(self):
        self.assertEqual(
            parse_font_stack("  'Noto Sans CJK SC' ,  Arial "),
            ["Noto Sans CJK SC", "Arial"],
        )


class FontStackTests(unittest.TestCase):
    def test_sc_first_is_clean(self):
        self.assertEqual(check_font_stack(parse_font_stack(GOOD_STACK)), [])

    def test_latin_before_sc_is_clean(self):
        # Latin families first are fine; only CJK order matters.
        stack = f'Helvetica, Arial, {GOOD_STACK}'
        self.assertEqual(check_font_stack(parse_font_stack(stack)), [])

    def test_jp_before_sc_is_error(self):
        findings = check_font_stack(
            parse_font_stack('"Hiragino Sans", "PingFang SC", sans-serif')
        )
        self.assertEqual(codes(findings), ["stack-order"])
        self.assertEqual(findings[0].severity, "error")

    def test_jp_only_stack_is_error(self):
        findings = check_font_stack(
            parse_font_stack('"Noto Sans CJK JP", "Yu Gothic", sans-serif')
        )
        self.assertEqual(codes(findings), ["stack-order"])

    def test_tc_before_sc_is_error(self):
        findings = check_font_stack(
            parse_font_stack('"Microsoft JhengHei", "Microsoft YaHei"')
        )
        self.assertEqual(codes(findings), ["stack-order"])

    def test_bogus_noto_sans_sc(self):
        findings = check_font_stack(
            parse_font_stack('"Noto Sans SC", "PingFang SC", sans-serif')
        )
        self.assertEqual(codes(findings), ["bogus-family"])
        self.assertIn("Noto Sans CJK SC", findings[0].message)

    def test_no_cjk_family_warns(self):
        findings = check_font_stack(parse_font_stack("Arial, sans-serif"))
        self.assertEqual(codes(findings), ["no-sc-family"])
        self.assertEqual(findings[0].severity, "warning")

    def test_css_variable_stack_skipped(self):
        self.assertEqual(check_font_stack(parse_font_stack("var(--font-sans)")), [])


class HtmlDocumentTests(unittest.TestCase):
    def test_good_document(self):
        self.assertEqual(check_html_text(doc(GOOD_STACK)), [])

    def test_missing_lang(self):
        findings = check_html_text(doc(GOOD_STACK, html_attrs=""))
        self.assertEqual(codes(findings), ["missing-lang"])

    def test_wrong_lang_en(self):
        findings = check_html_text(doc(GOOD_STACK, html_attrs='lang="en"'))
        self.assertEqual(codes(findings), ["wrong-lang"])

    def test_wrong_lang_ja(self):
        findings = check_html_text(doc(GOOD_STACK, html_attrs='lang="ja"'))
        self.assertEqual(codes(findings), ["wrong-lang"])

    def test_traditional_lang(self):
        findings = check_html_text(doc(GOOD_STACK, html_attrs='lang="zh-TW"'))
        self.assertEqual(codes(findings), ["wrong-lang"])

    def test_ambiguous_zh(self):
        findings = check_html_text(doc(GOOD_STACK, html_attrs='lang="zh"'))
        self.assertEqual(codes(findings), ["ambiguous-lang"])

    def test_zh_hans_accepted(self):
        self.assertEqual(
            check_html_text(doc(GOOD_STACK, html_attrs='lang="zh-Hans-CN"')), []
        )

    def test_no_html_element(self):
        findings = check_html_text("<p>中文</p>")
        self.assertEqual(codes(findings), ["missing-lang"])

    def test_bad_stack_in_style_block(self):
        findings = check_html_text(doc('"Hiragino Sans", sans-serif'))
        self.assertEqual(codes(findings), ["stack-order"])

    def test_inline_style_checked(self):
        html = (
            '<!DOCTYPE html><html lang="zh-CN"><body>'
            '<p style="font-family: \'Noto Sans SC\', sans-serif">中文</p>'
            "</body></html>"
        )
        findings = check_html_text(html)
        self.assertIn("bogus-family", codes(findings))

    def test_line_numbers_reported(self):
        html = (
            "<!DOCTYPE html>\n<html>\n<head></head>\n"
            "<body>中文</body>\n</html>\n"
        )
        findings = check_html_text(html, source="page.html")
        self.assertEqual(findings[0].line, 2)
        self.assertEqual(findings[0].source, "page.html")


class CssTextTests(unittest.TestCase):
    def test_font_face_definition_skipped(self):
        css = (
            '@font-face { font-family: "Noto Sans SC"; '
            'src: url("noto.woff2"); }\n'
            f"body {{ font-family: {GOOD_STACK}; }}"
        )
        self.assertEqual(check_css_text(css), [])

    def test_font_shorthand(self):
        css = 'body { font: 16px/1.5 "Hiragino Sans", sans-serif; }'
        self.assertEqual(codes(check_css_text(css)), ["stack-order"])

    def test_font_shorthand_good(self):
        css = f"body {{ font: italic 16px {GOOD_STACK}; }}"
        self.assertEqual(check_css_text(css), [])

    def test_font_inherit_skipped(self):
        self.assertEqual(check_css_text("p { font: inherit; }"), [])

    def test_comments_ignored(self):
        css = (
            '/* font-family: "Hiragino Sans"; */\n'
            f"body {{ font-family: {GOOD_STACK}; }}"
        )
        self.assertEqual(check_css_text(css), [])


if __name__ == "__main__":
    unittest.main()
