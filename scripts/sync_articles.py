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


def related_news_id(highlight_id: str, highlight: dict, news_records: dict) -> str | None:
    """Return the news record id when a highlight is a copy of that news story."""
    source_id = str(highlight.get("sourceNewsId") or "").strip()
    if source_id and isinstance(news_records.get(source_id), dict):
        source = news_records[source_id]
        if plain_text(source.get("title")) and str(source.get("text") or "").strip():
            return source_id

    # Legacy copies created before sourceNewsId was added are matched exactly,
    # using the same fallback rule as the CMS.
    try:
        highlight_created = float(highlight.get("created") or 0)
    except (TypeError, ValueError):
        highlight_created = 0
    if highlight_created <= 0:
        return None

    for news_id, news_item in news_records.items():
        if not isinstance(news_item, dict):
            continue
        try:
            news_created = float(news_item.get("created") or 0)
        except (TypeError, ValueError):
            continue
        if (
            news_created > 0
            and news_created == highlight_created
            and str(news_item.get("title") or "") == str(highlight.get("title") or "")
            and str(news_item.get("text") or "") == str(highlight.get("text") or "")
            and str(news_item.get("imageUrl") or "") == str(highlight.get("imageUrl") or "")
            and plain_text(news_item.get("title"))
            and str(news_item.get("text") or "").strip()
        ):
            return str(news_id)
    return None


def article_path(collection: str, record_id: str, title: object) -> str:
    return "/" + collection + "/" + slugify(title) + "-" + safe_id(record_id) + ".html"


def created_datetime(record: dict) -> datetime:
    try:
        milliseconds = float(record.get("created") or 0)
        if milliseconds > 0:
            return datetime.fromtimestamp(milliseconds / 1000, tz=TZ)
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return datetime.now(TZ)


DUTCH_MONTHS = (
    "januari", "februari", "maart", "april", "mei", "juni",
    "juli", "augustus", "september", "oktober", "november", "december",
)


def parse_event_date(value: object):
    """Parse the CMS date field, which stores the date the event took place."""
    try:
        return datetime.strptime(str(value or "").strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def format_event_date(value: object) -> str:
    event_date = parse_event_date(value)
    if not event_date:
        return "Datum niet vermeld"
    return (
        f"{event_date.day} {DUTCH_MONTHS[event_date.month - 1]} "
        f"{event_date.year}"
    )


def archive_sort_key(item: tuple[str, dict]):
    """Order archive cards by event date, not by the date they were entered."""
    record = item[1]
    event_date = parse_event_date(record.get("date"))
    if event_date:
        return (1, event_date.toordinal())
    try:
        created = float(record.get("created") or 0)
    except (TypeError, ValueError):
        created = 0
    return (0, created)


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
<script src="/analytics.js" defer></script>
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
    news_records = fetch_collection("news") if collection == "highlights" else {}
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

        # A highlight copied from a news item links to the news page instead
        # of creating a second page with the same content.
        if collection == "highlights" and related_news_id(str(raw_id), record, news_records):
            continue

        record_id = safe_id(raw_id)
        filename = slugify(title) + "-" + record_id + ".html"
        canonical = SITE + article_path(directory, record_id, title)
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




def build_highlights_archive() -> None:
    records = fetch_collection("highlights")
    news_records = fetch_collection("news")
    cards = []
    for raw_id, record in sorted(
        records.items(),
        key=lambda item: archive_sort_key(item) if isinstance(item[1], dict) else (0, 0),
        reverse=True,
    ):
        if not isinstance(record, dict):
            continue
        title = plain_text(record.get("title"))
        text = plain_text(record.get("text"))
        if not title or not text:
            continue
        record_id = safe_id(raw_id)
        duplicate_news_id = related_news_id(str(raw_id), record, news_records)
        if duplicate_news_id:
            news_item = news_records[duplicate_news_id]
            url = article_path("nieuws", duplicate_news_id, news_item.get("title"))
        else:
            url = article_path("highlights", record_id, title)
        date_text = format_event_date(record.get("date"))
        excerpt = text if len(text) <= 230 else text[:227].rsplit(" ", 1)[0].rstrip(" ,.;:-") + "..."
        image_url = str(record.get("imageUrl") or "").strip()
        image_html = ""
        if re.fullmatch(r'https://[^\s"<>]+', image_url, flags=re.IGNORECASE):
            image_html = '<img src="' + html.escape(image_url, quote=True) + '" alt="' + html.escape(title, quote=True) + '" loading="lazy">'
        cards.append(
            '<article class="story-card">' + image_html
            + '<div class="story-content"><p class="story-date">Datum gebeurtenis: ' + html.escape(date_text) + '</p>'
            + '<h2><a href="' + html.escape(url, quote=True) + '">' + html.escape(title) + '</a></h2>'
            + '<p>' + html.escape(excerpt) + '</p>'
            + '<a class="read-more" href="' + html.escape(url, quote=True) + '">Lees het volledige verhaal</a>'
            + '</div></article>'
        )

    page = """<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<script src="/analytics.js" defer></script>
<title>Verhalen en activiteiten | HV Novitas Hulst</title>
<meta name="description" content="Bekijk de verhalen, activiteiten en hoogtepunten van HV Novitas. Van jeugdhandbal en toernooien tot recreatief handbal in Hulst en Zeeuws-Vlaanderen.">
<link rel="canonical" href="https://www.hvnovitas.nl/highlights.html">
<meta property="og:type" content="website">
<meta property="og:title" content="Verhalen en activiteiten | HV Novitas">
<meta property="og:description" content="Verhalen en hoogtepunten van handbalvereniging HV Novitas in Hulst.">
<meta property="og:url" content="https://www.hvnovitas.nl/highlights.html">
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f4f6;color:#242424;font-family:Arial,Helvetica,sans-serif;line-height:1.6}
header{background:#171717;color:#fff;padding:17px 22px;border-bottom:5px solid #ff6a00;font-weight:800;font-size:19px}
main{max-width:1050px;margin:0 auto;padding:32px 20px 50px}
h1{font-size:clamp(28px,5vw,39px);line-height:1.2;margin:0 0 8px;color:#171717}
.intro{color:#5f6368;margin:0 0 25px;max-width:780px}
.story-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.story-card{overflow:hidden;background:#fff;border-radius:13px;box-shadow:0 3px 14px rgba(0,0,0,.05)}
.story-card img{display:block;width:100%;height:220px;object-fit:cover;background:#eee}
.story-content{padding:20px}
.story-date{font-size:13px;color:#777;margin:0 0 6px}
.story-card h2{font-size:21px;line-height:1.3;margin:0 0 10px}
.story-card h2 a{color:#191919;text-decoration:none}
.story-card h2 a:hover,.read-more:hover{text-decoration:underline}
.story-card p:not(.story-date){color:#555;margin:0 0 14px}
.read-more{color:#b84b00;font-weight:700;text-decoration:none}
.back{display:inline-block;margin-bottom:18px;color:#b84b00;text-decoration:none;font-weight:700}
footer{max-width:1050px;margin:0 auto;padding:0 20px 28px;color:#777;font-size:13px}
@media(max-width:700px){main{padding:22px 12px 35px}.story-grid{grid-template-columns:1fr}.story-card img{height:200px}}
</style>
</head>
<body>
<header>HV NOVITAS</header>
<main>
<a class="back" href="https://www.hvnovitas.nl/">← Terug naar de homepage</a>
<h1>Verhalen en activiteiten van HV Novitas</h1>
<p class="intro">Hier vind je onze verhalen en hoogtepunten: over jeugdhandbal, wedstrijden, toernooien, schoolhandbal, recreatief handbal, activiteiten en alles wat onze vereniging in Hulst bezighoudt.</p>
<div class="story-grid">
%%CARDS%%
</div>
</main>
<footer>HV Novitas · Handbalclub in Hulst, Zeeuws-Vlaanderen</footer>
</body>
</html>
"""
    page = page.replace("%%CARDS%%", "\n".join(cards) if cards else "<p>Er zijn nog geen verhalen gepubliceerd.</p>")
    (ROOT / "highlights.html").write_text("<!-- NOVITAS_GENERATED_HIGHLIGHTS_ARCHIVE -->\n" + page, encoding="utf-8")


def main() -> None:
    news_count = sync_collection("news", "nieuws")
    highlight_count = sync_collection("highlights", "highlights")
    build_highlights_archive()
    print("Gepubliceerd: " + str(news_count) + " nieuwsartikelen en " + str(highlight_count) + " highlights plus het openbare overzicht.")


if __name__ == "__main__":
    main()
