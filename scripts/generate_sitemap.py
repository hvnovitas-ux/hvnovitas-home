#!/usr/bin/env python3
"""Build the HV Novitas XML sitemap from public HTML pages in this repository.

A page is omitted when its HTML declares noindex for robots or googlebot.
This keeps embedded fragments and unpublished pages out of Google's sitemap.
"""
from __future__ import annotations

import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE_ORIGIN = "https://www.hvnovitas.nl"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", SITEMAP_NAMESPACE)


class PageMetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.noindex = False
        self.canonical: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        if tag.lower() == "meta" and values.get("name", "").lower() in {"robots", "googlebot"}:
            directives = {part.strip().lower() for part in values.get("content", "").split(",")}
            if "noindex" in directives:
                self.noindex = True
        elif tag.lower() == "link":
            rel = {part.strip().lower() for part in values.get("rel", "").split()}
            href = values.get("href", "").strip()
            if "canonical" in rel and href and self.canonical is None:
                self.canonical = href


def last_modified(path: Path) -> str | None:
    relative = path.relative_to(ROOT).as_posix()
    result = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", relative],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    value = result.stdout.strip()
    return value or None


def public_url(path: Path, canonical: str | None) -> str | None:
    if canonical:
        parsed = urlsplit(canonical)
        if parsed.scheme != "https" or parsed.netloc.lower() != "www.hvnovitas.nl":
            print(f"Skipping {path.relative_to(ROOT)}: canonical is outside the site: {canonical}", file=sys.stderr)
            return None
        return canonical.split("#", 1)[0].split("?", 1)[0]

    relative = path.relative_to(ROOT).as_posix()
    if relative == "index.html":
        route = "/"
    elif relative.endswith("/index.html"):
        route = "/" + relative[:-len("index.html")]
    else:
        route = "/" + relative
    return SITE_ORIGIN + route


def build_sitemap() -> bytes:
    root = ET.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    seen: set[str] = set()
    pages = sorted(ROOT.rglob("*.html"))

    for page in pages:
        if any(part.startswith(".") for part in page.relative_to(ROOT).parts):
            continue
        try:
            parser = PageMetadataParser()
            parser.feed(page.read_text(encoding="utf-8"))
            parser.close()
        except (OSError, UnicodeDecodeError) as error:
            print(f"Skipping unreadable page {page}: {error}", file=sys.stderr)
            continue

        if parser.noindex:
            continue

        loc = public_url(page, parser.canonical)
        if not loc or loc in seen:
            continue
        seen.add(loc)

        url_element = ET.SubElement(root, f"{{{SITEMAP_NAMESPACE}}}url")
        ET.SubElement(url_element, f"{{{SITEMAP_NAMESPACE}}}loc").text = loc
        modified = last_modified(page)
        if modified:
            ET.SubElement(url_element, f"{{{SITEMAP_NAMESPACE}}}lastmod").text = modified

    if not seen:
        raise RuntimeError("No indexable HTML pages were found; refusing to write an empty sitemap.")

    ET.indent(root, space="  ")
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8") + b"\n"


def main() -> None:
    output = ROOT / "sitemap.xml"
    xml_bytes = build_sitemap()
    # Parse the generated XML before writing so malformed output never replaces the live sitemap.
    ET.fromstring(xml_bytes)
    output.write_bytes(xml_bytes)
    print(f"Generated {output.name} with {xml_bytes.count(b'<url>')} public URLs.")


if __name__ == "__main__":
    main()
