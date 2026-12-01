#!/usr/bin/env python3
"""Synchronize public Firebase news and selected highlights to static article pages.

Only pages carrying this script's marker are replaced or removed. Short notices still
receive a shareable URL, but are marked noindex so the sitemap focuses on useful stories.
"""
from __future__ import annotations

import html
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "https://hv-novitas-beheer-default-rtdb.europe-west1.firebasedatabase.app"
SITE = "https://www.hvnovitas.nl"
USER_AGENT = "HVNovitasArticlePublisher/1.0"
MANAGED_MARKER = "<!-- NOVITAS_GENERATED_ARTICLE:"


def fetch_collection(name: str) -> dict:
    url = f"{DATABASE}/{name}.json"
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError(f"Firebase collection '{name}' returned an unexpected value.")
    return payload


def plain_text(value: object) -> str:
    text = str(value or "")
    text = re.sub(r"<[^>]*>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def slugify(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:85].strip("-") or "novitas-verhaal"


def safe_id(value: object) -> str:
    result = re.sub(r"[^A-Za-z0-9_-]", "", str(value or ""))
    if not result:
        raise ValueError("Firebase record has an invalid or empty id.")
    return result


def published_datetime(record: dict) -> datetime:
    try:
        timestamp = float(record.get("created") or 0)
        if timestamp > 0:
            return datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return datetime.now(timezone.utc)


def format_date(value: datetime) -> str:
    return value.astimezone().strftime("%-d %B %Y")


def make_description(text: str, title: str) -> str:
    source = plain_text(text) or title
    if len(source) <= 155:
        return source
    shortened = source[:152].rsplit(" ", 1)[0].rstrip(" ,.;:-")
    return shortened + "..."


def render_paragraphs(value: object) -> str:
    raw = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw:
        return "<p>Lees meer over dit bericht van HV Novitas.</p>"
    blocks = re.split(r"\n\s*\n", raw)
    paragraphs = []
    for block in blocks:
        safe = html.escape(block.strip()).replace("\n", "<br>\n")
        if safe:
            paragraphs.append(f"<p>{safe}</p>")
    return "\n".join(paragraphs)


def render_page(record: dict, collection: str, record_id: str, url: str) -> tuple[str, bool]:
    title = plain_text(record.get("title")) or "Nieuws van HV Novitas"
    body_text = plain_text(record.get("text"))
    description = make_description(body_text, title)
    created = published_datetime(record)
    published_iso = created.isoformat(timespec="seconds").replace("+00:00", "Z")
    displayed_date = format_date(created)
    image_url = str(record.get("imageUrl") or "").strip()
    if not re.match(r"^https://", image_url, re.IGNORECASE):
        image_url = ""
    is_highlight = collection == "highlights"
    event_date = str(record.get("date") or "").strip() if is_highlight else ""
    words = len(body_text.split())
    indexable = words >= 50 or len(body_text) >= 300
    robots = "" if indexable else '<meta name="robots" content="noindex,follow">'
    image_markup = (
        f'<img class="article-image" src="{html.escape(image_url, quote=True)}" '
        f'alt="{html.escape(title, quote=True)}" loading="eager">'
        if image_url else ""
    )
    og_image = f'<meta property="og:image" content="{html.escape(image_url, quote=True)}">' if image_url else ""
    paragraphs = render_paragraphs(record.get("text"))
    event_markup = (
        f'<p class="event-date"><strong>Datum:</strong> {html.escape(event_date)}</p>'
        if event_date else ""
    )
    article_type = "Article" if is_highlight else "NewsArticle"
    schema = {
        "@context": "https://schema.org",
        "@type": article_type,
        "headline": title,
        "description": description,
        "datePublished": published_iso,
        "dateModified": published_iso,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Organization", "name": "HV Novitas"},
        "publisher": {"@type": "Organization", "name": "HV Novitas"},
    }
    if image_url:
        schema["image"] = [image_url]
    if event_date:
        schema["about"] = event_date
    schema_json = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")
    page_title = f"{title} | HV Novitas"
    page = """<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%%PAGE_TITLE%%</title>
<meta name="description" content="%%DESCRIPTION%%">
%%ROBOTS%%
<link rel="canonical" href="%%CANONICAL%%">
<meta property="og:type" content="article">
<meta property="og:site_name" content="HV Novitas">
<meta property="og:title" content="%%PAGE_TITLE%%">
<meta property="og:description" content="%%DESCRIPTION%%">
<meta property="og:url" content="%%CANONICAL%%">
%%OG_IMAGE%%
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">%%SCHEMA%%</script>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f4f6;color:#242424;font-family:Arial,Helvetica,sans-serif;line-height:1.7}
header{background:#171717;color:#fff;padding:17px 22px;border-bottom:5px solid #ff6a00}
.header-inner,main,footer{max-width:900px;margin:0 auto}
.brand{font-size:19px;font-weight:800;letter-spacing:.3px}
main{padding:34px 22px 50px}
.back{display:inline-block;color:#bb4b00;text-decoration:none;font-weight:700;margin-bottom:20px}
article{background:#fff;border-radius:14px;padding:clamp(20px,4vw,38px);box-shadow:0 5px 22px rgba(0,0,0,.06)}
h1{font-size:clamp(28px,5vw,40px);line-height:1.2;margin:0 0 12px;color:#171717}
.meta{color:#707070;font-size:14px;margin-bottom:22px}
.article-image{display:block;width:100%;height:auto;max-height:520px;object-fit:cover;border-radius:10px;margin:0 0 24px}
.article-copy{font-size:17px;overflow-wrap:anywhere}
.article-copy p{margin:0 0 1.15em}
.event-date{background:#fff3e9;border-left:4px solid #ff6a00;padding:10px 14px;margin:0 0 20px}
.cta{margin-top:24px;padding-top:18px;border-top:1px solid #eee}
.cta a{color:#bb4b00;font-weight:700}
footer{padding:0 22px 28px;color:#777;font-size:13px}
@media(max-width:600px){main{padding:22px 12px 35px}article{padding:20px 16px}.article-copy{font-size:16px}}
</style>
</head>
<body>
<header><div class="header-inner"><div class="brand">HV NOVITAS</div></div></header>
<main>
<a class="back" href="https://www.hvnovitas.nl/news.html">← Terug naar alle nieuwsberichten</a>
<article>
<h1>%%TITLE%%</h1>
<div class="meta">%%DATE%% · HV Novitas %%KIND%%</div>
%%IMAGE%%
%%EVENT_DATE%%
<div class="article-copy">%%BODY%%</div>
<div class="cta">Meer nieuws en informatie over handbal in Hulst vind je op <a href="https://www.hvnovitas.nl/">hvnovitas.nl</a>.</div>
</article>
</main>
<footer>HV Novitas · Hulst, Zeeuws-Vlaanderen</footer>
</body>
</html>
"""
    replacements = {
        "%%PAGE_TITLE%%": html.escape(page_title, quote=True),
        "%%DESCRIPTION%%": html.escape(description, quote=True),
        "%%ROBOTS%%": robots,
        "%%CANONICAL%%": html.escape(url, quote=True),
        "%%OG_IMAGE%%": og_image,
        "%%SCHEMA%%": schema_json,
        "%%TITLE%%": html.escape(title),
        "%%DATE%%": html.escape(displayed_date),
        "%%KIND%%": "highlight" if is_highlight else "nieuwsbericht",
        "%%IMAGE%%": image_markup,
        "%%EVENT_DATE%%": event_markup,
        "%%BODY%%": paragraphs,
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    return MANAGED_MARKER + f" {collection} -->\n" + page, indexable


def sync_collection(collection: str, output_dir: str, only_selected: bool = False) -> tuple[int, int]:
    records = fetch_collection(collection)
    target = ROOT / output_dir
    target.mkdir(parents=True, exist_ok=True)
    desired: set[str] = set()
    generated = 0
    indexable_count = 0

    for raw_id, record in records.items():
        if not isinstance(record, dict):
            continue
        if only_selected and record.get("publishAsArticle") is not True:
            continue
        title = plain_text(record.get("title"))
        if not title:
            continue
        record_id = safe_id(raw_id)
        filename = f"{slugify(title)}-{record_id}.html"
        url = f"{SITE}/{output_dir}/{filename}"
        content, indexable = render_page(record, collection, record_id, url)
        path = target / filename
        desired.add(filename)
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
        generated += 1
        indexable_count += int(indexable)

    # Remove only pages previously created by this generator.
    for path in target.glob("*.html"):
        if path.name in desired:
            continue
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if existing.startswith(MANAGED_MARKER):
            path.unlink()

    return generated, indexable_count


def main() -> None:
    news_total, news_indexable = sync_collection("news", "nieuws")
    highlight_total, highlight_indexable = sync_collection("highlights", "highlights", only_selected=True)
    print(
        "Article sync complete: "
        f"{news_total} news pages ({news_indexable} indexable); "
        f"{highlight_total} selected highlight pages ({highlight_indexable} indexable)."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Article sync failed: {error}", file=sys.stderr)
        raise
