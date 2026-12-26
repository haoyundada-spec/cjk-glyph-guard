# cjk-glyph-guard

[![CI](https://github.com/haoyundada-spec/cjk-glyph-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/haoyundada-spec/cjk-glyph-guard/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**Catch silent Japanese-glyph fallback in Simplified Chinese rendering — before it ships.**

Many Han characters are drawn differently in Simplified Chinese (SC),
Japanese (JP), Traditional Chinese (TC), Hong Kong (HK) and Korean (KR)
typefaces. When a renderer picks the wrong regional face, nothing
errors: the text is still "Chinese", just with the wrong glyph forms —
the kind of bug that survives code review and screenshots, and that
native readers notice immediately.

`cjk-glyph-guard` checks the three places this silently goes wrong:

1. **Font files / collections** — which regional faces a `.ttf` /
   `.otf` / `.ttc` actually contains, and which one a renderer gets by
   default.
2. **HTML/CSS** — missing `lang="zh-CN"`, font stacks whose first CJK
   family is not an SC family, and the bogus family name
   `"Noto Sans SC"`.
3. **Pixels** — render a canary string in two font choices and diff
   them, so "I think this is SC" becomes a number.

The core is standard-library only (Python ≥ 3.10). Pillow is an
optional extra used only for the canary renderer.

## The trap

On Linux, `NotoSansCJK-Regular.ttc` bundles ten faces. Renderers that
load a `.ttc` without an explicit index get **index 0 — the Japanese
face**. Simplified Chinese is **index 2**:

```console
$ cjk-glyph-guard fonts /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc (TTC collection, 10 face(s))
  [0] JP      Noto Sans CJK JP <- default (index 0)
  [1] KR      Noto Sans CJK KR
  [2] SC      Noto Sans CJK SC <- SC
  [3] TC      Noto Sans CJK TC
  [4] HK      Noto Sans CJK HK
  [5] JP      Noto Sans Mono CJK JP
  [6] KR      Noto Sans Mono CJK KR
  [7] SC      Noto Sans Mono CJK SC <- SC
  [8] TC      Noto Sans Mono CJK TC
  [9] HK      Noto Sans Mono CJK HK
  warning: silent-fallback trap: default index 0 is JP (Noto Sans CJK JP), not SC; renderers that load this .ttc without an explicit index will use JP glyphs — pass index=2 for Simplified Chinese
```

So `ImageFont.truetype("NotoSansCJK-Regular.ttc", 120)` in Pillow — no
index — draws Japanese glyph forms in your Simplified Chinese image,
cover, subtitle or document. The same class of bug exists on the web:
a page without `lang="zh-CN"`, or with a stack like
`"Noto Sans SC", "Hiragino Sans", ...` (`"Noto Sans SC"` matches no
locally installed Noto CJK font — the local family is
`"Noto Sans CJK SC"` — and Hiragino is a Japanese family), falls back
to JP forms in the browser.

## The canary characters

Seven characters expose the difference at a glance: **直真避过这画复**

| Characters | Simplified Chinese (SC) | Japanese (JP) |
| --- | --- | --- |
| 直 真 | bottom stroke is a clean flat horizontal, no left enclosure | lower-left corner is boxed in |
| 避 过 这 | 辶 radical has a single dot | 辶 radical uses the two-dot ⻌ shape |
| 画 复 | SC stroke shapes | JP stroke shapes |

If your rendering pipeline draws these the JP way, Simplified Chinese
readers are seeing Japanese glyph forms everywhere else too.

## Install

Not on PyPI (yet). Install from GitHub:

```bash
pip install git+https://github.com/haoyundada-spec/cjk-glyph-guard
# with the optional Pillow extra for canary rendering:
pip install "cjk-glyph-guard[pillow] @ git+https://github.com/haoyundada-spec/cjk-glyph-guard"
```

Or run from a checkout without installing:

```bash
git clone https://github.com/haoyundada-spec/cjk-glyph-guard
cd cjk-glyph-guard
PYTHONPATH=src python -m cjk_glyph_guard --help
```

## Usage

### Inspect font files

```console
$ cjk-glyph-guard fonts ~/fonts/NotoSansCJKSC-Regular.otf
/home/user/fonts/NotoSansCJKSC-Regular.otf (OTF font, 1 face(s))
  [0] SC      Noto Sans CJK SC <- default (index 0) <- SC
  ok: default face is SC
```

Exit code is `1` when a warning is raised (e.g. the TTC trap above),
`0` when every file's default face is SC, `2` on I/O or parse errors.
Add `--json` for machine-readable output.

### Check HTML/CSS

```console
$ cjk-glyph-guard check-html examples/bad.html
examples/bad.html:2: error [missing-lang] <html> has no lang attribute; without lang="zh-CN" browsers may fall back to Japanese glyph forms for Simplified Chinese text
examples/bad.html:11: warning [bogus-family] "Noto Sans SC" matches no locally installed Noto CJK font (the local family is "Noto Sans CJK SC"); this stack entry silently matches nothing unless the page loads a webfont under exactly that name
examples/bad.html:11: error [stack-order] first CJK family in the stack is "Hiragino Sans" (JP), listed before any SC family; browsers will use JP glyph forms for Simplified Chinese text — move an SC family first

$ cjk-glyph-guard check-html examples/good.html
examples/good.html: ok
```

Checks performed:

- `<html lang>` present and Simplified Chinese (`zh-CN`, `zh-Hans`, …);
  missing, Traditional (`zh-TW`/`zh-HK`/`zh-Hant`), ambiguous (`zh`)
  or unrelated values are flagged.
- Every `font-family` stack (inline `style`, `<style>` blocks, the
  `font` shorthand, and standalone `.css` files): the first CJK family
  must be an SC family; a stack with no CJK family at all is flagged
  because glyph selection is then left entirely to browser fallback.
- The bogus family names `"Noto Sans SC"` / `"Noto Serif SC"` (unless
  you really do load a webfont under that name — `@font-face`
  definitions are not flagged).

A stack that passes:

```css
font-family: "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC",
             "Microsoft YaHei", sans-serif;
```

together with `<html lang="zh-CN">`.

### Canary pixel diff (needs Pillow)

```console
$ cjk-glyph-guard canary \
    --font-a ~/fonts/NotoSansCJKSC-Regular.otf \
    --font-b /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --index-b 0
canary text: 直真避过这画复 (size 120)
  A: /home/user/fonts/NotoSansCJKSC-Regular.otf index=None (Noto Sans CJK SC Regular)
  B: /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc index=0 (Noto Sans CJK JP Regular)
differing pixels: 13011 / 235440 (5.53%)
different: the two choices draw different glyph forms
```

Exit code is `1` when the two choices draw **identical** glyphs for
the canary string (if you expected SC vs JP, one choice is not what
you think it is), `0` when they differ. Use it in a build step to
prove the font you resolved really is the SC face, e.g. compare your
pipeline's font choice against a known-JP face and require a non-zero
diff, or against a known-SC face and require zero.

### Python API

```python
from cjk_glyph_guard import analyze_font_file, check_html_file

report = analyze_font_file("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
report.default_variant  # 'JP'  <- the trap
report.sc_index         # 2
report.warnings         # ['silent-fallback trap: ...']

findings = check_html_file("page.html")
for finding in findings:
    print(finding)      # page.html:2: error [missing-lang] ...
```

## How it works

- **Font inspection** is a small dependency-free sfnt reader: it walks
  the TTC header (or single-face header), reads each face's `name`
  table (family / subfamily / full / PostScript names), and classifies
  the regional variant from `CJK<region>` markers and known family
  names (PingFang SC, Microsoft YaHei, Hiragino Sans, Malgun Gothic,
  …). No fontTools required.
- **HTML/CSS checking** uses `html.parser` plus targeted regexes over
  `style` attributes and `<style>` blocks. It is deliberately not a
  full CSS parser: `@font-face` definitions and stacks built on CSS
  variables are skipped rather than guessed at.
- **Canary diffing** renders 直真避过这画复 with Pillow at a fixed size
  on identical canvases and counts differing pixels.

Exit codes everywhere: `0` clean, `1` findings, `2` usage/I/O error —
so each subcommand can gate a CI step or a pre-render hook.

## 中文简介

`cjk-glyph-guard` 用来抓简体中文渲染里悄悄发生的「日文字形回退」：
文字看起来还是中文，字形却已经是日文的了，代码评审和截图都很难发现。

它查三处：

1. **字体文件**：`.ttc` 集合里到底有哪些区域字面、渲染器默认拿到的是
   哪一个。Linux 上 `NotoSansCJK-Regular.ttc` 的默认 index 0 是日文
   JP，简体 SC 是 index 2；不写 index 加载，就会用日文字形渲染简体
   文本，而且不报错。
2. **HTML/CSS**：`<html>` 没写 `lang="zh-CN"`、字体栈里第一个 CJK
   字体不是简体字体、以及写错的字体名 `"Noto Sans SC"`（本机字体族
   名是 `"Noto Sans CJK SC"`，写错就匹配不到、静默失效）。正确写法：
   `<html lang="zh-CN">` 加字体栈
   `"Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif`。
3. **像素金丝雀**：用 Pillow 渲染「直真避过这画复」并对比两个字体
   选择的像素差异——直/真底部在简体里是干净的平横、无左包框，
   避/过/这的辶在简体里是单点。差异为 0 就说明你以为的 SC 其实
   不是 SC。

核心功能只用 Python 标准库（≥ 3.10），Pillow 是可选依赖。退出码：
`0` 干净、`1` 有问题、`2` 用法/IO 错误，方便接进 CI 或渲染前检查。

## Roadmap

- Check `fontconfig` resolution (`fc-match`) against the intended
  variant, for Linux pipelines that resolve families by name.
- Scan CSS in `.vue` / `.svelte` / JSX `style` objects.
- Recognise more regional family names and variable-font `name`
  records; report weight/style coverage per face.
- Optional canary PNG output for eyeballing, and a `--expect-sc`
  mode that fails unless a face both classifies as SC and diffs
  against a JP reference.
- Publish to PyPI once the CLI surface settles.

## Contributing

Issues and pull requests are welcome — especially new regional family
names, real-world stacks that are misclassified, and font files whose
`name` tables this parser gets wrong. See
[CONTRIBUTING.md](CONTRIBUTING.md). Please keep claims in issues/PRs
verifiable (font file, family name, browser/OS) — this project exists
because glyph fallback is easy to assert and hard to see.

## License

[MIT](LICENSE) © 2026 haoyundada-spec
