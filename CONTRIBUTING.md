# Contributing

Thanks for helping catch glyph fallback before it ships.

## Development setup

No dependencies are needed for the core package or the test suite
(Python ≥ 3.10, standard library only):

```bash
git clone https://github.com/haoyundada-spec/cjk-glyph-guard
cd cjk-glyph-guard
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m cjk_glyph_guard check-html examples/bad.html
```

Pillow is only needed to exercise the `canary` subcommand:

```bash
pip install -e ".[pillow]"
```

Tests that need Pillow or specific system fonts skip themselves when
those are absent; font-parser tests use synthetic sfnt/TTC fixtures
(`tests/font_factory.py`) so they run anywhere.

## What is especially welcome

- **Regional family names** the classifier or HTML checker does not
  know yet. Include the exact family name and which region it belongs
  to (SC/TC/HK/JP/KR), ideally with a source.
- **Misclassifications**: a font file or CSS stack the tool judges
  wrongly. A minimal reproduction (font `name` strings, or the stack)
  beats a screenshot.
- **Parser robustness**: real-world `name` tables (variable fonts,
  TrueType Collections with DSIG tables, Mac-platform records) that
  break the reader.

## Ground rules

- Keep the core standard-library only. New runtime dependencies need a
  strong justification; optional extras are the escape hatch.
- Every behaviour change comes with a test. Prefer synthetic fixtures
  over committing binary font files.
- Claims must be verifiable. This project exists because glyph
  fallback is easy to assert and hard to see — show the font file,
  family name, or pixel diff behind a claim.
- Exit-code semantics are part of the public interface:
  `0` clean, `1` findings, `2` usage/I/O error. Don't change them
  casually.

## Pull requests

Small, focused PRs merge fastest. Describe what was wrong, how you
verified the fix (command output is great), and update `CHANGELOG.md`
under an "Unreleased" heading.
