#!/usr/bin/env python3
"""Monthly check of PBS brand premiums and PBS listings for the medicines on the site.

1. Reads the PBS brand-premium table and keeps the rows for the site's medicines,
   writing data/premiums.json. The schedule is split by the brand's first letter
   (?initial=a ... z; the bare URL shows only "A"), so every letter page is read. The costs page renders that list, so the figures on
   the site always match the PBS list as of the last run. If anything differs from
   last month the script prints PREMIUMS_CHANGED and one line for each difference, so the workflow can open a note.
2. Fetches every PBS item page cited in the content (item 10205D and so on), confirms
   it still exists, and records its schedule, authority level, price and brands with
   the 'a' (brand substitution permitted) flag — shown on each medicine page. A page that does not answer keeps its last good
   details (and is asked again next time); an item the PBS says is not there is printed and the script exits 1, so
   the workflow raises an issue — a delisting needs a human to update the wording.
Fails loudly if the premium table cannot be parsed; the old data file is kept.
"""
import json, pathlib, re, sys, time
import requests
from bs4 import BeautifulSoup

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from sitegen import shared  # noqa: E402  (content/medicines.json with its shared wording filled in)

OUT = R / "data" / "premiums.json"
URL = "https://www.pbs.gov.au/browse/brand-premium"
H = {"User-Agent": "gamsa/1.0 (+https://gamsa.au)"}

def generics():
    m = shared.load(R)["medicines"]
    words = set()
    for x in m:
        for part in re.split(r"[+/,]| and ", x["generic"].lower()):
            part = part.strip()
            if len(part) > 4: words.add(part)
    return sorted(words)

# Rows that match a generic name on the site but are not medicines the site covers:
# combined contraceptive pills (levonorgestrel + ethinylestradiol, e.g. Levlen ED) and
# doxycycline 100 mg: most of its PBS listings are for other infections, and the premium table does not say which listing a row is.
EXCLUDE = ("ethinylestradiol", "doxycycline 100 mg")
LETTERS = "abcdefghilmnopqrstuvwyz"   # fallback if the letter links cannot be read (checked 17 Oct 2026)


def letters(html):
    """The letters the schedule is split into, from the page's own ?initial= links."""
    found = sorted(set(re.findall(r"[?&]initial=([a-z])\b", html)))
    return found or list(LETTERS)


def parse_premium_table(html, words):
    """Rows of one brand premium page that belong to the site's medicines. None if the page has no table."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table: return None
    rows = []
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) < 7: continue
        for d in tds[1].select(".au-legend__item"): d.decompose()
        cell = lambda i: re.sub(r"\s+", " ", tds[i].get_text(" ")).strip()
        product = cell(1)
        if not any(w in product.lower() for w in words): continue
        if any(x in product.lower() for x in EXCLUDE): continue
        m = re.search(r"\$(\d+\.\d{2})", cell(5))
        if not m: continue
        bench = [re.sub(r"\s+", " ", a.get_text()).strip() for a in tds[6].find_all("a")] or [cell(6)]
        rows.append({"brand": cell(0), "product": product, "packs": cell(2), "units": cell(3),
                     "repeats": cell(4), "premium": m.group(1), "benchmark": bench})
    return rows


def premium_rows(words, get=None):
    get = get or (lambda url: requests.get(url, timeout=60, headers=H).text)
    first = get(URL)
    if parse_premium_table(first, words) is None:
        raise SystemExit("FAIL: no table on the brand premium page — layout changed")
    rows, seen = [], set()
    for l in letters(first):
        html = get(URL + "?initial=" + l)
        part = parse_premium_table(html, words)
        if part is None:
            if "No records found" in html: continue      # a letter with no premium brands (Q on 1 Oct 2026)
            raise SystemExit(f"FAIL: no table on the brand premium page for '{l}' — layout changed")
        for r in part:
            key = json.dumps(r, sort_keys=True)
            if key not in seen: seen.add(key); rows.append(r)
        time.sleep(0.3)
    if not rows: raise SystemExit("FAIL: brand premium table parsed but no rows matched — check the parser")
    return rows


# PBS item numbers the site mentions only to say they are gone. Checking them each month would report them missing for ever.
# 2114G: testosterone enantate (Primoteston Depot), deleted from the PBS on 1 February 2018; cited in three reference lists.
DELISTED = {"2114G"}


def listing_codes():
    """Every PBS item number on the site: four or five digits and a capital letter, wherever it stands in the text.
    Until Dec 2026 a number was read only within 40 characters of the word "item" or "PBS", so the later numbers in a list
    ("items 8761D, 8762E, 8763F ...") were never checked: 11 live items were missed (full review M2).
    The change log is left out: it is history. A colour (#24408E, the blue in the pride flag) is not an item number: on
    28 Dec 2026 it was looked up as one, and the refresh reported a missing listing."""
    codes = set()
    for f in (R / "content").glob("*.json"):
        if f.name != "changes.json": codes |= set(re.findall(r"(?<![#\w])\d{4,5}[A-Z]\b", f.read_text()))
    return sorted(codes - DELISTED)

def parse_item(html, code):
    """One PBS item page: schedule, authority level, price, and brands with the
    'a' flag (brand substitution permitted)."""
    soup = BeautifulSoup(html, "html.parser")
    if not re.search(r"\b" + code + r"\b", html) or "Page not found" in html: return None
    text = lambda e: re.sub(r"\s+", " ", e.get_text(" ")).strip() if e else ""
    item = {"name": text(soup.select_one("h1")), "schedule": "", "authority": "", "dpmq": "", "general": "", "brands": []}
    # The PBS site serves Vue custom elements in the raw HTML.
    item["schedule"] = text(soup.select_one('medicine-info-row[title="Schedule"]'))
    item["authority"] = text(soup.select_one('medicine-info-row[title="Authority"]'))
    strip = lambda t: re.sub(r"^.*?:\s*", "", t)
    item["dpmq"] = strip(text(soup.select_one("td.col-dpmq")))
    item["general"] = strip(text(soup.select_one("td.col-general-patient-charge")))
    for tr in soup.select("tr.row-brand"):
        a = tr.select_one("td.col-brand-name a")
        if a: item["brands"].append({"name": text(a), "sub": bool(tr.select_one('legend-item[code="a"]'))})
    return item

def check_listings(codes, old=None, get=None, pause=0.5):
    """(items, missing, unread). missing: the PBS answered and the item is not there. unread: no proper answer after three
    tries, so the last good details stay (until Dec 2026 one timeout took an item's prices off the site for a month)."""
    get = get or (lambda url: requests.get(url, timeout=60, headers=H))
    items, missing, unread = {}, [], []
    for c in codes:
        it = gone = None
        for attempt in range(3):
            try:
                r = get(f"https://www.pbs.gov.au/medicine/item/{c}")
                it = parse_item(r.text, c) if r.status_code == 200 else None
                gone = r.status_code in (404, 410) or (r.status_code == 200 and "Page not found" in r.text)
            except Exception:
                it = gone = None
            if it or gone: break
            time.sleep(pause * 10 * (attempt + 1))
        if it: items[c] = it
        elif gone: missing.append(c)
        else:
            unread.append(c)
            if (old or {}).get(c): items[c] = old[c]
        time.sleep(pause)
    return items, missing, unread

def what_changed(old, rows, items, missing=()):
    """One plain line for each difference from last time. Until Jan 2027 the alert printed every premium, changed or not."""
    out, key = [], lambda r: (r["brand"], r["product"], r["packs"])
    was, now = ({key(r): r for r in x} for x in (old.get("rows") or [], rows))
    for k in sorted({*was, *now}):
        name, a, b = f"{k[0]} | {k[1]} | {k[2]} pack(s)", was.get(k), now.get(k)
        if not a: out.append(f"new premium: {name}: ${b['premium']}")
        elif not b: out.append(f"premium gone: {name} (was ${a['premium']})")
        elif a["premium"] != b["premium"]: out.append(f"premium: {name}: ${a['premium']} -> ${b['premium']}")
        elif a != b: out.append(f"{name}: repeats, pack size or the brands without a premium changed")
    before = old.get("items") or {}
    for c in sorted({*before, *items}):
        a, b = before.get(c), items.get(c); name = f"item {c} {(b or a)['name']}"; n = len(out)
        if a == b: continue
        if not a: out.append(f"{name}: checked for the first time"); continue
        if not b: out.append(f"{name}: " + ("not on the PBS site any more" if c in missing else "GAMSA no longer mentions it")); continue
        for f, label in (("name", "name"), ("schedule", "schedule"), ("authority", "authority"), ("dpmq", "full price"), ("general", "general patient price")):
            if a.get(f) != b.get(f): out.append(f"{name}: {label}: {a.get(f) or 'none'} -> {b.get(f) or 'none'}")
        x, y = ({i["name"]: i["sub"] for i in d.get("brands", [])} for d in (a, b)); both = [i for i in y if i in x]
        for label, names in (("brand no longer listed", [i for i in x if i not in y]), ("new brand", [i for i in y if i not in x]),
                             ("pharmacist can now swap", [i for i in both if y[i] and not x[i]]),
                             ("pharmacist can no longer swap", [i for i in both if x[i] and not y[i]])):
            if names: out.append(f"{name}: {label}: {', '.join(names)}")
        if len(out) == n: out.append(f"{name}: only the order of the brands changed")
    if not out and (old.get("rows") != rows or before != items): out.append("only the order of the premium list changed")
    return out

def main():
    words = generics()
    rows = premium_rows(words)
    codes = listing_codes()
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    items, missing, unread = check_listings(codes, old.get("items"))
    if len(unread) * 2 > len(codes):
        raise SystemExit(f"FAIL: {len(unread)} of {len(codes)} PBS item pages could not be read; the old file is kept")
    changed = what_changed(old, rows, items, missing)
    OUT.write_text(json.dumps({"checkedAt": time.strftime("%-d %b %Y"), "rows": rows, "items": items,
                               "listings": {"checked": codes, "missing": missing, "unread": unread}}, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(rows)} premium rows for the site's medicines; {len(codes)} PBS items checked")
    if changed:
        print("PREMIUMS_CHANGED")
        for line in changed: print("  ", line)
    if unread:
        print("Could not be read this time (last good details kept): " + ", ".join(unread))
    if missing:
        print("LISTING_MISSING:", ", ".join(missing), file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
