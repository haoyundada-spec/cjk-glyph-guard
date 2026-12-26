"""Command-line interface for cjk-glyph-guard.

Subcommands:

- ``fonts <path>...``       inspect font files / collections
- ``check-html <path>...``  check HTML (or CSS) files for SC fallback mistakes
- ``canary``                render the canary string in two faces and diff

Exit codes: 0 = clean, 1 = findings, 2 = usage or I/O error.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .canary import CANARY_TEXT, CanaryUnavailable, compare_canary
from .fonts import FontParseError, analyze_font_file
from .html_check import check_html_file

EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2


def _cmd_fonts(args: argparse.Namespace) -> int:
    reports = []
    had_error = False
    had_findings = False
    for path in args.paths:
        try:
            report = analyze_font_file(path)
        except (OSError, FontParseError) as exc:
            print(f"error: {path}: {exc}", file=sys.stderr)
            had_error = True
            continue
        reports.append(report)
        if report.warnings:
            had_findings = True

    if args.json:
        print(json.dumps([r.to_dict() for r in reports], ensure_ascii=False, indent=2))
    else:
        for report in reports:
            kind = "collection" if report.is_collection else "font"
            print(f"{report.path} ({report.format} {kind}, {len(report.faces)} face(s))")
            for face in report.faces:
                marker = " <- default (index 0)" if face.index == 0 else ""
                sc = " <- SC" if face.variant == "SC" else ""
                print(
                    f"  [{face.index}] {face.variant:<7} {face.display_name}"
                    f"{marker}{sc}"
                )
            for warning in report.warnings:
                print(f"  warning: {warning}")
            if not report.warnings:
                print("  ok: default face is SC")

    if had_error:
        return EXIT_ERROR
    return EXIT_FINDINGS if had_findings else EXIT_CLEAN


def _cmd_check_html(args: argparse.Namespace) -> int:
    all_findings = []
    had_error = False
    for path in args.paths:
        try:
            findings = check_html_file(path)
        except OSError as exc:
            print(f"error: {path}: {exc}", file=sys.stderr)
            had_error = True
            continue
        all_findings.extend(findings)
        if not args.json:
            if findings:
                for finding in findings:
                    print(finding)
            else:
                print(f"{path}: ok")

    if args.json:
        print(
            json.dumps(
                [f.to_dict() for f in all_findings], ensure_ascii=False, indent=2
            )
        )

    if had_error:
        return EXIT_ERROR
    return EXIT_FINDINGS if all_findings else EXIT_CLEAN


def _cmd_canary(args: argparse.Namespace) -> int:
    try:
        result = compare_canary(
            args.font_a,
            args.font_b,
            index_a=args.index_a,
            index_b=args.index_b,
            size=args.size,
            text=args.text,
        )
    except CanaryUnavailable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except Exception as exc:  # Pillow raises OSError for unreadable fonts
        print(f"error: could not render canary: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"canary text: {result.text} (size {result.size})")
        print(f"  A: {result.font_a} index={result.index_a} ({result.name_a})")
        print(f"  B: {result.font_b} index={result.index_b} ({result.name_b})")
        print(
            f"differing pixels: {result.differing_pixels} / "
            f"{result.total_pixels} ({result.ratio:.2%})"
        )
        if result.identical:
            print(
                "identical: both choices draw the same glyphs for the "
                "canary string — if you expected SC vs JP, one choice is "
                "not what you think it is"
            )
        else:
            print("different: the two choices draw different glyph forms")

    return EXIT_FINDINGS if result.identical else EXIT_CLEAN


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cjk-glyph-guard",
        description=(
            "Catch silent Japanese-glyph fallback in Simplified Chinese "
            "rendering — before it ships."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fonts = sub.add_parser(
        "fonts", help="inspect font files/collections and classify CJK variants"
    )
    p_fonts.add_argument("paths", nargs="+", metavar="PATH", help=".ttf/.otf/.ttc files")
    p_fonts.add_argument("--json", action="store_true", help="emit JSON")
    p_fonts.set_defaults(func=_cmd_fonts)

    p_html = sub.add_parser(
        "check-html", help="check HTML/CSS files for SC fallback mistakes"
    )
    p_html.add_argument("paths", nargs="+", metavar="PATH", help=".html/.css files")
    p_html.add_argument("--json", action="store_true", help="emit JSON")
    p_html.set_defaults(func=_cmd_check_html)

    p_canary = sub.add_parser(
        "canary", help="render the canary string in two font faces and diff pixels"
    )
    p_canary.add_argument("--font-a", required=True, help="first font file")
    p_canary.add_argument("--index-a", type=int, default=None, help="face index in --font-a (.ttc)")
    p_canary.add_argument("--font-b", required=True, help="second font file")
    p_canary.add_argument("--index-b", type=int, default=None, help="face index in --font-b (.ttc)")
    p_canary.add_argument("--size", type=int, default=120, help="render size in px (default 120)")
    p_canary.add_argument("--text", default=CANARY_TEXT, help=f"canary text (default {CANARY_TEXT})")
    p_canary.add_argument("--json", action="store_true", help="emit JSON")
    p_canary.set_defaults(func=_cmd_canary)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
