#!/usr/bin/env python3
"""TEMPORARY probe 2 (14 Dec 2026): what a blocked page looks like, and what the Internet Archive copies look like."""
import re, time
import requests

HONEST = {"User-Agent": "Mozilla/5.0 (compatible; GAMSA-update-watch; +https://gamsa.au/about)"}
ARCHIVE_UA = {"User-Agent": "GAMSA-update-watch (+https://gamsa.au; weekly check of public health pages)"}

for u in ["https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people", "https://www.health.gov.au/news"]:
    try:
        r = requests.get(u, headers=HONEST, timeout=(10, 15))
        print("DIRECT", u, r.status_code, len(r.text)); print(r.text[:700].replace("\n", " ")); print()
    except Exception as e:
        print("DIRECT", u, type(e).__name__)

def stats(text):
    t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", text)
    return dict(bytes=len(text), links=len(re.findall(r"(?i)<a\b[^>]*href=", t)), items=len(re.findall(r"(?i)<(item|entry)\b", t)),
                title=(re.search(r"(?is)<title[^>]*>(.*?)</title>", t) or [0, ""])[1].strip()[:70])

for u in ["https://www.health.gov.au/news", "https://www.health.gov.au/news/rss.xml", "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people",
          "https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml", "https://www.tga.gov.au/feeds/alert/safety-alerts.xml"]:
    t = time.time()
    try:
        r = requests.get("https://web.archive.org/save/" + u, headers=ARCHIVE_UA, timeout=120, allow_redirects=False)
        loc = r.headers.get("Location", "") + " " + r.headers.get("Content-Location", "")
        m = re.search(r"/web/(\d{14})", loc)
        print("SAVE", u, r.status_code, round(time.time() - t), "s; copy:", m.group(1) if m else None, "| headers:", {k: v for k, v in r.headers.items() if k.lower() in ("x-ts", "x-cache-key", "link", "retry-after")})
        ts = m.group(1) if m else None
    except Exception as e:
        print("SAVE", u, type(e).__name__, round(time.time() - t), "s"); ts = None
    if ts:
        try:
            c = requests.get(f"https://web.archive.org/web/{ts}id_/{u}", headers=ARCHIVE_UA, timeout=60)
            print("   COPY", c.status_code, stats(c.text), "| starts:", c.text[:120].replace("\n", " "))
        except Exception as e:
            print("   COPY", type(e).__name__)
    time.sleep(2)
