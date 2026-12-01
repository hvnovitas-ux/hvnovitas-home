#!/usr/bin/env python3
"""Publish Firebase news and highlight records as static, indexable article pages."""
from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "https://hv-novitas-beheer-default-rtdb.europe-west1.firebasedatabase.app"
SITE = "https://www.hvnovitas.nl"
TZ = ZoneInfo("Europe/Amsterdam")
MARKER = "<!-- NOVITAS_GENERATED_ARTICLE:"


def fetch_collection(name: str) -> dict:
    request = Request(
        f"{DATABASE}/{name}.json",
        headers={"User-Agent": "HVNovitasArticlePublisher/1.0", "Accept": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Firebase collection {name} is not an object.")
    return data


def plain_text(value: object) -> str:
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]*>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def slugify(value: object) -> str:
    value = unicodedata.normalize("NFKD", str(value or "").lower())
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:85].strip("-") or "novitas-verhaal"


def safe_id(value: object) -> str:
    result = re.sub(r"[^A-Za-z0-9_-]", "", str(value or ""))
    if not result:
        raise ValueError("Firebase record contains an invalid id.")
    return result


def created_datetime(record: dict) -> datetime:
    try:
        milliseconds = float(record.get("created") or 0)
        if milliseconds > 0:
            return datetime.fromtimestamp(milliseconds / 1000, tz=TZ)
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return datetime.now(TZ)


def meta_description(body: str, title: str) -> str:
    source = body or title
    if len(source) <= 155:
        return source
    return source[:152].rsplit(" ", 1)[0].rstrip(" ,.;:-") + "..."


def body_html(value: object) -> str:
    raw = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw:
        return "<p>Lees het verhaal van HV Novitas.</p>"
    result = []
    for block in re.split(r"\n\s*\n", raw):
        block = block.strip()
        if block:
            safe = html.escape(block).replace("\n", "<br>\n")
            result.append("<p>" + safe + "</p>")
    return "\n".join(result)


def render(record: dict, collection: str, record_id: str, canonical: str) -> str:
    title = plain_text(record.get("title")) or "Nieuws van HV Novitas"
    body = plain_text(record.get("text"))
    description = meta_description(body, title)
    created = created_datetime(record)
    iso_date = created.isoformat(timespec="seconds")
    display_date = created.strftime("%-d %B %Y")
    kind = "highlight" if collection == "highlights" else "nieuwsbericht"
    image_url = str(record.get("imageUrl") or "").strip()
    if not re.fullmatch(r"https://[^\s\"'<>]+", image_url, flags=re.IGNORECASE):
        image_url = ""

    image_html = ""
    if image_url:
        safe_image = html.escape(image_url, quote=True)
        safe_alt = html.escape(title, quote=True)
        image_html = '<img class="article-image" src="' + safe_image + '" alt="' + safe_alt + '" loading="eager">'
    og_image = ""
    schema_image = ""
    if image_url:
        safe_image = html.escape(image_url, quote=True)
        og_image = '<meta property="og:image" content="' + safe_image + '">'
        schema_image = '"image": ' + json.dumps([image_url], ensure_ascii=False) + ','

    event_date_html = ""
    extra_about = ""
    if collection == "highlights" and record.get("date"):
        event_date = html.escape(str(record.get("date")))
        event_date_html = '<p class="event-date"><strong>Datum:</strong> ' + event_date + '</p>'
        extra_about = '"about": ' + json.dumps(str(record.get("date")), ensure_ascii=False) + ','

    schema = (
        '{"@context":"https://schema.org","@type":"Article",'
        '"headline":' + json.dumps(title, ensure_ascii=False) + ','
        '"description":' + json.dumps(description, ensure_ascii=False) + ','
        '"datePublished":' + json.dumps(iso_date) + ','
        '"dateModified":' + json.dumps(iso_date) + ','
        '"mainEntityOfPage":{"@type":"WebPage","@id":' + json.dumps(canonical) + '},'
        '"author":{"@type":"Organization","name":"HV Novitas"},'
        '"publisher":{"@type":"Organization","name":"HV Novitas"},'
        + schema_image + extra_about + '"inLanguage":"nl-NL"}'
    ).replace("<", "\\u003c")

    safe_title = html.escape(title)
    safe_page_title = html.escape(title + " | HV Novitas", quote=True)
    safe_description = html.escape(description, quote=True)
    safe_canonical = html.escape(canonical, quote=True)
    page = """<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%%PAGE_TITLE%%</title>
<meta name="description" content="%%DESCRIPTION%%">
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
.back{display:inline-block;color:#b84b00;text-decoration:none;font-weight:700;margin-bottom:20px}
article{background:#fff;border-radius:14px;padding:clamp(20px,4vw,38px);box-shadow:0 5px 22px rgba(0,0,0,.06)}
h1{font-size:clamp(28px,5vw,40px);line-height:1.2;margin:0 0 12px;color:#171717}
.meta{color:#707070;font-size:14px;margin-bottom:22px}
.article-image{display:block;width:100%;height:auto;max-height:520px;object-fit:cover;border-radius:10px;margin:0 0 24px}
.article-copy{font-size:17px;overflow-wrap:anywhere}
.article-copy p{margin:0 0 1.15em}
.event-date{background:#fff3e9;border-left:4px solid #ff6a00;padding:10px 14px;margin:0 0 20px}
.cta{margin-top:24px;padding-top:18px;border-top:1px solid #eee}
.cta a{color:#b84b00;font-weight:700}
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
        "%%PAGE_TITLE%%": safe_page_title,
        "%%DESCRIPTION%%": safe_description,
        "%%CANONICAL%%": safe_canonical,
        "%%OG_IMAGE%%": og_image,
        "%%SCHEMA%%": schema,
        "%%TITLE%%": safe_title,
        "%%DATE%%": html.escape(display_date),
        "%%KIND%%": kind,
        "%%IMAGE%%": image_html,
        "%%EVENT_DATE%%": event_date_html,
        "%%BODY%%": body_html(record.get("text")),
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    return MARKER + " " + collection + " -->\n" + page


def sync_collection(collection: str, directory: str) -> int:
    records = fetch_collection(collection)
    target = ROOT / directory
    target.mkdir(parents=True, exist_ok=True)
    keep = set()
    count = 0

    for raw_id, record in records.items():
        if not isinstance(record, dict):
            continue
        title = plain_text(record.get("title"))
        text = str(record.get("text") or "").strip()
        if not title or not text:
            continue
        record_id = safe_id(raw_id)
        filename = slugify(title) + "-" + record_id + ".html"
        canonical = SITE + "/" + directory + "/" + filename
        content = render(record, collection, record_id, canonical)
        target_file = target / filename
        keep.add(filename)
        if not target_file.exists() or target_file.read_text(encoding="utf-8") != content:
            target_file.write_text(content, encoding="utf-8")
        count += 1

    # Delete only HTML files carrying this generator's marker.
    for target_file in target.glob("*.html"):
        if target_file.name in keep:
            continue
        try:
            old_content = target_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if old_content.startswith(MARKER):
            target_file.unlink()
    return count


def main() -> None:
    news_count = sync_collection("news", "nieuws")
    highlight_count = sync_collection("highlights", "highlights")
    print("Gepubliceerd: " + str(news_count) + " nieuwsartikelen en " + str(highlight_count) + " highlights.")


if __name__ == "__main__":
    main()
