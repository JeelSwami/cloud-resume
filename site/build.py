#!/usr/bin/env python3
"""Build the static resume site from content/*.json into dist/.

Standard library only, so it runs the same on a laptop and in CI:

    python3 site/build.py                      # relative links
    SITE_URL=https://example.org python3 site/build.py   # adds canonical + hreflang
    BASE_PATH=/cloud-resume python3 site/build.py        # site served below a path
"""
from __future__ import annotations

import json
import os
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
STATIC = ROOT / "site" / "static"
DIST = ROOT / "dist"
LANGS = ("en", "de")
DEFAULT_LANG = "en"
BASE = os.environ.get("BASE_PATH", "").rstrip("/")


def e(value: object) -> str:
    return escape(str(value), quote=True)


def head(c: dict, lang: str, site_url: str, page_path: str, robots: str = "") -> str:
    lines = [
        "<!doctype html>",
        f'<html lang="{e(lang)}">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(c['name'])} | {e(c['title'])}</title>",
        f'<meta name="description" content="{e(c["description"])}">',
    ]
    if robots:
        lines.append(f'<meta name="robots" content="{e(robots)}">')
    if site_url and page_path:
        lines.append(f'<link rel="canonical" href="{e(site_url)}/{e(lang)}/">')
        for other in LANGS:
            lines.append(
                f'<link rel="alternate" hreflang="{other}" href="{e(site_url)}/{other}/">'
            )
        lines.append(
            f'<link rel="alternate" hreflang="x-default" href="{e(site_url)}/{DEFAULT_LANG}/">'
        )
    lines += [
        f'<link rel="icon" href="{BASE}/assets/favicon.svg" type="image/svg+xml">',
        f'<link rel="stylesheet" href="{BASE}/assets/style.css">',
        "</head>",
    ]
    return "\n".join(lines)


def section(title: str, body: str, ident: str) -> str:
    return (
        f'<section aria-labelledby="{ident}">\n'
        f'<h2 id="{ident}">{e(title)}</h2>\n{body}\n</section>'
    )


def meta_line(*parts: object) -> str:
    meta = " · ".join(e(x) for x in parts if x)
    return f'\n<p class="meta">{meta}</p>' if meta else ""


def render_experience(items: list[dict]) -> str:
    out = []
    for item in items:
        points = "\n".join(f"<li>{e(p)}</li>" for p in item["points"])
        out.append(
            f'<article class="entry">\n<h3>{e(item["role"])}</h3>'
            f'{meta_line(item.get("org"), item.get("period"))}\n'
            f"<ul>\n{points}\n</ul>\n</article>"
        )
    return "\n".join(out)


def render_education(items: list[dict]) -> str:
    out = []
    for item in items:
        out.append(
            f'<article class="entry">\n<h3>{e(item["degree"])}</h3>'
            f'{meta_line(item.get("org"), item.get("period"))}\n'
            f'<p>{e(item["text"])}</p>\n</article>'
        )
    return "\n".join(out)


def render_publications(items: list[dict]) -> str:
    rows = []
    for item in items:
        link = ""
        if item.get("url"):
            shown = item["url"].removeprefix("https://")
            link = f' <a href="{e(item["url"])}" rel="noopener">{e(shown)}</a>'
        rows.append(f"<li>{e(item['text'])}{link}</li>")
    return '<ol class="pubs">\n' + "\n".join(rows) + "\n</ol>"


def render_plain_list(items: list[str]) -> str:
    return '<ul class="plain">\n' + "\n".join(f"<li>{e(i)}</li>" for i in items) + "\n</ul>"


def render_projects(items: list[dict]) -> str:
    out = []
    for item in items:
        name = e(item["name"])
        if item.get("url"):
            name = f'<a href="{e(item["url"])}" rel="noopener">{name}</a>'
        out.append(
            f'<article class="entry">\n<h3>{name}</h3>\n<p>{e(item["text"])}</p>\n</article>'
        )
    return "\n".join(out)


def render_skills(items: list[dict]) -> str:
    rows = "\n".join(
        f"<dt>{e(i['group'])}</dt>\n<dd>{e(i['items'])}</dd>" for i in items
    )
    return f'<dl class="skills">\n{rows}\n</dl>'


def render_links(items: list[dict]) -> str:
    rows = "\n".join(
        f'<li><a href="{e(i["url"])}" rel="me noopener">{e(i["label"])}</a></li>'
        for i in items
    )
    return f'<ul class="links">\n{rows}\n</ul>'


def render_page(c: dict, site_url: str) -> str:
    lang = c["lang"]
    other = next(l for l in LANGS if l != lang)
    L = c["labels"]
    source = (
        f' <a href="{e(c["source_url"])}" rel="noopener">{e(L["source"])}</a>.'
        if c.get("source_url")
        else ""
    )
    body = f"""<body>
<header class="top">
<div>
<h1>{e(c['name'])}</h1>
<p class="title">{e(c['title'])}</p>
<p class="meta">{e(c['location'])}</p>
</div>
<a class="switch" href="{BASE}/{other}/" hreflang="{other}" lang="{other}" title="{e(L['switch_title'])}">{e(L['switch'])}</a>
</header>
<main>
{section(L['profile'], f"<p>{e(c['summary'])}</p>", 'profile')}
{section(L['experience'], render_experience(c['experience']), 'experience')}
{section(L['projects'], render_projects(c['projects']), 'projects')}
{section(L['publications'], render_publications(c['publications']), 'publications')}
{section(L['education'], render_education(c['education']), 'education')}
{section(L['skills'], render_skills(c['skills']), 'skills')}
{section(L['talks'], render_plain_list(c['talks']), 'talks')}
{section(L['languages'], f"<p>{e(c['languages'])}</p>", 'languages')}
{section(L['links'], render_links(c['links']), 'links')}
</main>
<footer>
<p>{e(L['built'])}{source}</p>
<p class="screen-only">{e(L['print'])}</p>
<p class="screen-only" id="visits" hidden>{e(L['visits'])}: <span id="visit-count"></span></p>
</footer>
<script src="{BASE}/assets/app.js" defer></script>
</body>
</html>
"""
    return head(c, lang, site_url, f"{lang}/") + "\n" + body


def render_404(contents: dict[str, dict]) -> str:
    c = contents[DEFAULT_LANG]
    blocks = []
    for lang in LANGS:
        L = contents[lang]["labels"]
        blocks.append(
            f'<section lang="{lang}">\n<h2>{e(L["not_found_title"])}</h2>\n'
            f'<p>{e(L["not_found_text"])} '
            f'<a href="{BASE}/{lang}/">{e(L["not_found_link"])}</a></p>\n</section>'
        )
    body = (
        "<body>\n<header class=\"top\"><div><h1>404</h1></div></header>\n<main>\n"
        + "\n".join(blocks)
        + "\n</main>\n</body>\n</html>\n"
    )
    return head(c, DEFAULT_LANG, "", "", robots="noindex") + "\n" + body


def render_root() -> str:
    # CloudFront redirects "/" by Accept-Language before S3 is asked. This file
    # serves local previews and hosts without that redirect, where the script
    # sends German browsers to /de/.
    return f"""<!doctype html>
<html lang="{DEFAULT_LANG}">
<head>
<meta charset="utf-8">
<script>if (/^de\\b/i.test(navigator.language)) location.replace("{BASE}/de/");</script>
<meta http-equiv="refresh" content="0; url={BASE}/{DEFAULT_LANG}/">
<meta name="robots" content="noindex">
<title>Jeel Swami</title>
</head>
<body><p><a href="{BASE}/en/">English</a> · <a href="{BASE}/de/">Deutsch</a></p></body>
</html>
"""


def check_same_shape(a: object, b: object, path: str = "") -> None:
    """Fail the build if the two language files drift apart in structure."""
    if type(a) is not type(b):
        raise SystemExit(f"content mismatch at {path or '/'}: {type(a).__name__} vs {type(b).__name__}")
    if isinstance(a, dict):
        if a.keys() != b.keys():
            raise SystemExit(f"content mismatch at {path or '/'}: keys {sorted(a.keys() ^ b.keys())}")
        for k in a:
            check_same_shape(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            raise SystemExit(f"content mismatch at {path}: {len(a)} vs {len(b)} items")
        for i, (x, y) in enumerate(zip(a, b)):
            check_same_shape(x, y, f"{path}/{i}")


def main() -> None:
    site_url = os.environ.get("SITE_URL", "").rstrip("/")
    contents = {
        lang: json.loads((CONTENT / f"{lang}.json").read_text(encoding="utf-8"))
        for lang in LANGS
    }
    for lang, c in contents.items():
        if c["lang"] != lang:
            raise SystemExit(f"{lang}.json declares lang={c['lang']!r}")
    check_same_shape(contents["en"], contents["de"])

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST / "assets")
    for lang, c in contents.items():
        out = DIST / lang / "index.html"
        out.parent.mkdir(parents=True)
        out.write_text(render_page(c, site_url), encoding="utf-8")
    (DIST / "404.html").write_text(render_404(contents), encoding="utf-8")
    (DIST / "index.html").write_text(render_root(), encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    print(f"built {sum(1 for p in DIST.rglob('*') if p.is_file())} files into {DIST}")


if __name__ == "__main__":
    main()
