# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x   | ✅        |

## Reporting a vulnerability

Please report security issues privately via GitHub's
[private vulnerability reporting](https://github.com/haoyundada-spec/cjk-glyph-guard/security/advisories/new)
for this repository, rather than opening a public issue.

This tool parses untrusted input — font files (`.ttf` / `.otf` /
`.ttc`) and HTML/CSS — so parser robustness bugs (crashes, hangs,
excessive memory use on crafted files) are in scope even though the
tool itself holds no credentials and makes no network requests.
A minimal crafted file that reproduces the problem is the most useful
thing you can include.

You can expect an acknowledgement within a few days. Fixes for
confirmed issues will be released as a patch version and noted in
`CHANGELOG.md`.
