# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-26

### Added

- `fonts` subcommand: dependency-free sfnt/TTC inspection. Lists every
  face in a `.ttf` / `.otf` / `.ttc`, classifies each face's CJK
  variant (SC/TC/HK/JP/KR) from its `name` table, and warns about the
  silent-fallback trap when a collection's default index 0 is not SC
  (e.g. `NotoSansCJK-Regular.ttc`: index 0 is JP, SC is index 2).
- `check-html` subcommand: flags missing/wrong `<html lang>` (expects
  `zh-CN`), `font-family` stacks whose first CJK family is not an SC
  family, stacks with no CJK family, and the bogus `"Noto Sans SC"`
  family name. Reads inline styles, `<style>` blocks, the `font`
  shorthand and standalone `.css` files.
- `canary` subcommand (optional Pillow extra): renders the canary
  string 直真避过这画复 in two font faces and reports the
  differing-pixel count and ratio.
- `--json` output on every subcommand; exit codes `0` clean,
  `1` findings, `2` usage/I/O error.
- Python API: `analyze_font_file`, `classify_variant`,
  `check_html_text` / `check_html_file` / `check_css_text`,
  `compare_canary`.
- Examples (`examples/good.html`, `examples/bad.html`), unit tests
  (stdlib `unittest`, synthetic font fixtures, no Pillow or system
  fonts required) and GitHub Actions CI on Python 3.10–3.13.
