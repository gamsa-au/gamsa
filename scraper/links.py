#!/usr/bin/env python3
"""Monthly external link check over the built site (dist/).

Every external https link on every page is requested once. 2xx/3xx is fine; 401/403/405/429
are treated as "blocked to bots", not broken (government sites often refuse scripts).
404/410, 5xx and DNS/SSL failures are reported. Timeouts, dropped connections and incomplete certificate chains (page loads in browsers) are
listed separately as "could not check" (big .gov.au sites throttle GitHub's servers); they
do not raise the issue. Each host is checked one link at a time with a pause, so no site
is hammered. Writes /tmp/links.md and prints
LINKS_BROKEN when anything needs attention. Always exits 0: a dead outside link must
never stop the data refresh.

Dec 2026: the broken links are also kept in data/links-state.json ({"checkedAt", "broken": {url: {code, since,
checked}}}). build.py hands that list to the pages, which add "This link isn't working right now" next to each one.
`python scraper/links.py --recheck` (daily) asks only those links again and drops the ones that answer, so the
note goes away by itself within a day of the other site coming back.
"""
import re, html as H, pathlib, sys, time, json, datetime, concurrent.futures as cf
import requests, urllib3
urllib3.disable_warnings()

D = pathlib.Path(__file__).resolve().parents[1] / "dist"
STATE = pathlib.Path(__file__).resolve().parents[1] / "data" / "links-state.json"
SKIP = re.compile(r"fonts\.(googleapis|gstatic)|cloudflareinsights|challenges\.cloudflare|schema\.org|w3\.org|google\.com\.au/?$")
UA = {"User-Agent": "Mozilla/5.0 (compatible; GAMSA link check; +https://gamsa.au)"}

def pages():
    for f in D.rglob("*.html"):
        rel = "/" + str(f.relative_to(D)).removesuffix(".html").replace("index", "")
        yield rel, f.read_text(errors="ignore")

def urls_in(html):
    """Every outside address on a page, as a browser would open it (&amp; in the code is & in the address)."""
    return {H.unescape(u) for u in re.findall(r'href="(https://(?!gamsa\.au[/"])[^"]+)"', html)}

SOFT = ("CertChain", "ReadTimeout", "ConnectTimeout", "Timeout", "ConnectionError", "ChunkedEncodingError")

def check(url):
    for attempt in range(2):
        try:
            r = requests.get(url, headers=UA, timeout=20, allow_redirects=True, stream=True)
            r.close()
            if r.status_code in (429, 503) and attempt < 1: time.sleep(10); continue
            return r.status_code
        except Exception as exc:
            err = type(exc).__name__
            if "SSL" in err:
                # Some gov sites send an incomplete certificate chain: browsers fill the gap, Python does not.
                try:
                    r2 = requests.get(url, headers=UA, timeout=20, verify=False, allow_redirects=True, stream=True); r2.close()
                    if r2.status_code < 400: return "CertChain"
                except Exception: pass
                return err + " (certificate failed)"
            if "NameResolution" in str(exc): return err + " (site address failed)"
            time.sleep(3)
    return err

def by_host(urls):
    # A site that times out twice in a row is throttling us: mark the rest "could not check"
    # instead of waiting minutes per link (keeps the whole step to a few minutes).
    out, strikes = {}, 0
    for u in urls:
        if strikes >= 2: out[u] = "Timeout"; continue
        out[u] = check(u); time.sleep(1.5)
        strikes = strikes + 1 if out[u] in SOFT and out[u] != "CertChain" else 0
    return out

def main():
    where = {}
    for page, html in pages():
        for u in urls_in(html):
            if not SKIP.search(u):
                where.setdefault(u, set()).add(page)
    hosts = {}
    for u in where: hosts.setdefault(u.split("/")[2], []).append(u)
    res = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for part in ex.map(by_host, hosts.values()): res.update(part)
    soft = {u: c for u, c in res.items() if isinstance(c, str) and c in SOFT}
    bad = {u: c for u, c in res.items() if u not in soft and not (isinstance(c, int) and (c < 400 or c in (401, 403, 405, 429)))}
    print(f"links: {len(res)} checked, {len(bad)} broken, {len(soft)} could not check (timeouts)")
    if soft:
        print("Could not check (site slow or throttling GitHub): " + ", ".join(sorted({u.split('/')[2] for u in soft})))
    if bad:
        lines = [f"## Broken outside links ({len(bad)})\n"]
        for u, c in sorted(bad.items()):
            lines.append(f"- `{c}` {u}\n  on: {', '.join(sorted(where[u])[:5])}")
        pathlib.Path("/tmp/links.md").write_text("\n".join(lines) + "\n\nOften a page has moved: search the site for the new address and update the content JSON or data/manual.json.\n")
        print("LINKS_BROKEN")
    save_state(bad)
    return 0

def is_broken(c):
    return not (isinstance(c, int) and (c < 400 or c in (401, 403, 405, 429))) and c not in SOFT

def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"checkedAt": None, "broken": {}}

def save_state(bad):
    """Keep only links that are broken now; each keeps the day it was first seen broken."""
    today = datetime.date.today().isoformat()
    old = load_state().get("broken", {})
    broken = {u: {"code": str(c), "since": old.get(u, {}).get("since", today), "checked": today} for u, c in sorted(bad.items())}
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({"checkedAt": today, "broken": broken}, indent=1) + "\n")

def on_site():
    """Every outside link on the built pages now (same scan as main)."""
    found = set()
    for _, html in pages():
        found |= urls_in(html)
    return found

def recheck():
    """Daily: ask only the links listed as broken. One that answers again, or that is no longer on any page (the
    link was changed), is dropped, so its note disappears at the next rebuild. A timeout keeps the old entry (the
    site may only be throttling GitHub). Prints LINKS_CLEAR when nothing is left, so the "links" issue can close."""
    state = load_state()
    broken = state.get("broken", {})
    here = on_site() if D.exists() else None
    today = datetime.date.today().isoformat()
    still = {}
    for u, info in broken.items():
        if here is not None and u not in here:
            continue
        c = check(u)
        if c in SOFT:
            still[u] = info
        elif is_broken(c):
            still[u] = dict(info, code=str(c), checked=today)
        time.sleep(1.5)
    if broken:
        print(f"links: re-checked {len(broken)} broken, {len(broken) - len(still)} fixed or working again")
        STATE.write_text(json.dumps({"checkedAt": state.get("checkedAt"), "broken": still}, indent=1) + "\n")
    if not still:
        print("LINKS_CLEAR")
    return 0

if __name__ == "__main__":
    sys.exit(recheck() if "--recheck" in sys.argv[1:] else main())
