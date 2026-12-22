#!/usr/bin/env python3
"""Weekly totals from Cloudflare Web Analytics into data/analytics.json (hub item B-23, v19).

Run once a week by .github/workflows/analytics.yml. Reads two environment variables (GitHub secrets):
  CLOUDFLARE_ANALYTICS_TOKEN  read-only Cloudflare API token: Account > Account Analytics > Read
  CLOUDFLARE_ACCOUNT_ID       the Cloudflare account ID
If either is missing it prints "... not set, skipping" and exits 0 (nothing is written).
Optional: CLOUDFLARE_ANALYTICS_SITE_TAG (not secret) counts one Web Analytics site by its site tag
instead of filtering on the hostnames gamsa.au and www.gamsa.au.

What it writes (totals only): per week (Monday to Sunday, Adelaide time) page views, visits, and the top
pages, outside referrer hosts and countries. No IP addresses, user agents or per-visit rows are asked for.
Any entry with fewer than MIN_VIEWS page views, and any odd-looking path or host, is folded into "(other)",
so a single visit never shows. Cloudflare samples Web Analytics, so these are the same estimates the
dashboard shows. data/analytics.json is a data file: never in a release zip, never read by build.py.
The hub (gamsa.au/admin/hub) reads it for its "Web traffic" line, so nobody types visitor numbers in by hand.

Page speed (Dec 2026): each week also gets "speed", real visitors' Web Vitals (main content time and tap
response for the slowest quarter of visits, share of jumpy loads). The newest week prints SPEED_SLOW (and
writes /tmp/speed.md) when it misses Google's "good" limits, and the workflow opens a "speed" issue; otherwise
SPEED_OK, and an open "speed" issue closes. This replaced the weekly page-speed check from Ted's Mac.

Options: --weeks N   recent complete weeks to re-fetch each run (default 2; missing weeks are back-filled
                     up to BACKFILL weeks)
         --dry-run   print the JSON instead of writing it
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Australia/Adelaide")
    TZ_NAME = "Adelaide time"
except Exception:  # no tz database: fall back to UTC weeks
    TZ = dt.timezone.utc
    TZ_NAME = "UTC"

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "analytics.json"
API = "https://api.cloudflare.com/client/v4/graphql"
HOSTS = ["gamsa.au", "www.gamsa.au"]
MIN_VIEWS = 3      # list entries below this are folded into "(other)"
TOP = 10           # entries kept per list
BACKFILL = 12      # weeks fetched when the file is new or has gaps (Web Analytics keeps about six months)
KEEP = 104         # weeks kept in the file
# GAMSA moved to its own Cloudflare account on Monday 14 Dec 2026 (about 09:10 UTC, 7:40 PM Adelaide). Weeks that
# started before that Monday are only in the old account's Web Analytics, which this token can't read, so they are
# kept as recorded and never re-fetched (re-fetching would overwrite them with near-zero counts). The week of
# 7 Dec 2026 was never recorded here; it can still be seen in the old account's dashboard.
MOVED = dt.date(2026, 12, 14)
MOVED_NOTE = "Counts start at the move to GAMSA's own Cloudflare account (14 Dec 2026, about 7:40 PM Adelaide)."
SAFE_PATH = re.compile(r"^/[A-Za-z0-9/_.\-]{0,80}$")
SAFE_HOST = re.compile(r"^[a-z0-9][a-z0-9.\-]{0,79}$")
SAFE_COUNTRY = re.compile(r"^[A-Za-z][A-Za-z .'()\-]{0,59}$")

QUERY = """query ($account: string!) { viewer { accounts(filter: {accountTag: $account}) {
  total: rumPageloadEventsAdaptiveGroups(filter: %(f)s, limit: 1) { count sum { visits } }
  pages: rumPageloadEventsAdaptiveGroups(filter: %(f)s, limit: 50, orderBy: [count_DESC]) { count sum { visits } dimensions { requestPath } }
  referrers: rumPageloadEventsAdaptiveGroups(filter: %(f)s, limit: 50, orderBy: [count_DESC]) { count sum { visits } dimensions { refererHost } }
  countries: rumPageloadEventsAdaptiveGroups(filter: %(f)s, limit: 50, orderBy: [count_DESC]) { count sum { visits } dimensions { countryName } }
  vitals: rumWebVitalsEventsAdaptiveGroups(filter: %(f)s, limit: 1) { count quantiles { largestContentfulPaintP75 interactionToNextPaintP75 }
    sum { lcpGood lcpPoor lcpTotal inpGood inpPoor inpTotal clsGood clsPoor clsTotal } }
} } }"""
# Page speed (Dec 2026, replaces the weekly Chrome check on Ted's Mac): Cloudflare's real-visitor Web Vitals for
# the week. Google's "good" limits: the slowest quarter of loads (P75) shows the main content within 2.5 s (LCP)
# and answers a tap within 200 ms (INP), and few loads jump about (CLS). A week counts as slow only with enough
# loads to judge (SPEED_MIN), so one robot or one bad phone line can't raise an alarm.
LCP_LIMIT_S = 2.5
INP_LIMIT_MS = 200
POOR_SHARE = 0.25  # more than a quarter of loads rated "poor" on layout shift
SPEED_MIN = 20     # loads with a main-content time needed before a week is judged
SPEED_MD = pathlib.Path("/tmp/speed.md")


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def week_bounds(monday):
    start = dt.datetime.combine(monday, dt.time(0), TZ)
    end = dt.datetime.combine(monday + dt.timedelta(days=7), dt.time(0), TZ)
    return start, end


def gql_filter(start, end, site_tag, bots):
    parts = ['{datetime_geq: "%s", datetime_lt: "%s"}' % (iso(start), iso(end))]
    if site_tag:
        parts.append('{siteTag: %s}' % json.dumps(site_tag))
    else:
        parts.append('{requestHost_in: %s}' % json.dumps(HOSTS))
    if not bots:
        parts.append('{bot: 0}')
    return "{AND: [%s]}" % ", ".join(parts)


def post(token, body):
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "gamsa-analytics"})
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:300]
            if e.code >= 500 and attempt < 3:
                time.sleep(5 * attempt)
                continue
            raise RuntimeError("HTTP %s from the Cloudflare API: %s" % (e.code, text))
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(5 * attempt)
                continue
            raise RuntimeError("could not reach the Cloudflare API: %s" % e.reason)


def errors_of(resp):
    return [str(e.get("message", e)) for e in (resp.get("errors") or [])]


def fetch_week(token, account, monday, site_tag, state):
    """Return the raw account node for one week. state['bots'] becomes True if the bot filter is refused."""
    start, end = week_bounds(monday)
    while True:
        q = QUERY % {"f": gql_filter(start, end, site_tag, state["bots"])}
        resp = post(token, {"query": q, "variables": {"account": account}})
        errs = errors_of(resp)
        if errs and not state["bots"] and any("bot" in e.lower() for e in errs):
            print("NOTE the bot filter was refused; counting all page loads from now on")
            state["bots"] = True
            continue
        if errs:
            hint = ""
            if any(w in " ".join(errs).lower() for w in ("auth", "permission", "not authorized", "access")):
                hint = " (check the token has Account > Account Analytics > Read for this account)"
            raise RuntimeError("; ".join(errs)[:500] + hint)
        accounts = ((resp.get("data") or {}).get("viewer") or {}).get("accounts") or []
        if not accounts:
            raise RuntimeError("no account in the answer (check CLOUDFLARE_ACCOUNT_ID and the token's account)")
        return accounts[0], start, end


def num(row, visits=False):
    if visits:
        return int(((row or {}).get("sum") or {}).get("visits") or 0)
    return int((row or {}).get("count") or 0)


def top_list(rows, dim, key, ok, total_views, total_visits, rename=None):
    out = []
    for row in rows or []:
        name = ((row.get("dimensions") or {}).get(dim) or "").strip()
        if rename:
            name = rename(name)
        if len(out) < TOP and name and ok(name) and num(row) >= MIN_VIEWS:
            out.append({key: name, "views": num(row), "visits": num(row, True)})
    ov = total_views - sum(x["views"] for x in out)
    ovis = total_visits - sum(x["visits"] for x in out)
    if ov > 0 or ovis > 0:
        out.append({key: "(other)", "views": max(ov, 0), "visits": max(ovis, 0)})
    return out


def referrer_name(h):
    h = h.lower()
    if not h:
        return "(none or direct)"
    if h in HOSTS:
        return "(inside gamsa.au)"
    return h


def speed_of(node):
    """The week's page speed from Cloudflare's Web Vitals, in plain units, with slow=True and the reasons when a
    Google "good" limit is missed. None if Cloudflare sent no Web Vitals."""
    rows = node.get("vitals") or []
    if not rows:
        return None
    row = rows[0] or {}
    q, s = row.get("quantiles") or {}, row.get("sum") or {}
    n = lambda k: int(s.get(k) or 0)
    share = lambda part, total: round(n(part) / n(total), 3) if n(total) else None
    lcp = q.get("largestContentfulPaintP75")
    inp = q.get("interactionToNextPaintP75")
    out = {
        "loads": n("lcpTotal"),
        "lcpP75Seconds": round(lcp / 1e6, 2) if lcp is not None else None,   # Cloudflare gives microseconds
        "inpP75Ms": round(inp / 1e3) if inp is not None else None,
        "lcpGoodShare": share("lcpGood", "lcpTotal"), "lcpPoorShare": share("lcpPoor", "lcpTotal"),
        "inpPoorShare": share("inpPoor", "inpTotal"), "clsPoorShare": share("clsPoor", "clsTotal"),
    }
    why = []
    if out["loads"] >= SPEED_MIN:
        if out["lcpP75Seconds"] is not None and out["lcpP75Seconds"] > LCP_LIMIT_S:
            why.append("main content took %.1f s for the slowest quarter of visits (good is %.1f s or less)"
                       % (out["lcpP75Seconds"], LCP_LIMIT_S))
        if out["inpP75Ms"] is not None and out["inpP75Ms"] > INP_LIMIT_MS and n("inpTotal") >= SPEED_MIN:
            why.append("taps took %d ms to answer for the slowest quarter (good is %d ms or less)" % (out["inpP75Ms"], INP_LIMIT_MS))
        if (out["clsPoorShare"] or 0) > POOR_SHARE and n("clsTotal") >= SPEED_MIN:
            why.append("%d%% of loads jumped about while loading (good is 25%% or less)" % round(out["clsPoorShare"] * 100))
    out["slow"] = bool(why)
    if why:
        out["why"] = why
    return out


def speed_report(week):
    """Print SPEED_SLOW and write /tmp/speed.md (the issue text) when the newest week is slow, else SPEED_OK.
    Weeks without enough loads to judge print SPEED_OK too, so an open "speed" issue can close."""
    sp = (week or {}).get("speed") or {}
    if not sp.get("slow"):
        print("SPEED_OK week of %s: %s" % ((week or {}).get("week"),
              "%s loads, main content P75 %s s, taps P75 %s ms" % (sp.get("loads"), sp.get("lcpP75Seconds"), sp.get("inpP75Ms"))
              if sp else "no Web Vitals"))
        return
    SPEED_MD.write_text(
        "Real visitors found gamsa.au slow in the week starting %s (%d page loads measured by Cloudflare):\n\n%s\n\n"
        "What to do: open Cloudflare (GAMSA account) > Analytics & Logs > Web Analytics > gamsa.au > Core Web Vitals to "
        "see which pages and devices. A single slow week is often robots or a slow network; if it lasts two weeks, ask a "
        "web developer to look (page size, pictures, the 3D map). This issue closes itself after a week that is fine "
        "again.\n" % (week["week"], sp["loads"], "\n".join("- " + w for w in sp["why"])))
    print("SPEED_SLOW week of %s: %s" % (week["week"], "; ".join(sp["why"])))


def summarise(node, monday, start, end, bots_excluded=True):
    total = (node.get("total") or [{}])
    views, visits = num(total[0] if total else {}), num(total[0] if total else {}, True)
    ok_ref = lambda n: n.startswith("(") or bool(SAFE_HOST.match(n))
    return {
        "week": monday.isoformat(),
        "from": iso(start),
        "to": iso(end),
        "pageViews": views,
        "visits": visits,
        "botsExcluded": bots_excluded,
        "topPages": top_list(node.get("pages"), "requestPath", "path", lambda p: bool(SAFE_PATH.match(p)), views, visits),
        "topReferrers": top_list(node.get("referrers"), "refererHost", "host", ok_ref, views, visits, referrer_name),
        "topCountries": top_list(node.get("countries"), "countryName", "country", lambda c: bool(SAFE_COUNTRY.match(c)), views, visits),
        "speed": speed_of(node),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--weeks", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    token = os.environ.get("CLOUDFLARE_ANALYTICS_TOKEN", "").strip()
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    missing = [n for n, v in (("CLOUDFLARE_ANALYTICS_TOKEN", token), ("CLOUDFLARE_ACCOUNT_ID", account)) if not v]
    if missing:
        print("Secret(s) %s not set, skipping. Nothing was written." % ", ".join(missing))
        return 0
    site_tag = os.environ.get("CLOUDFLARE_ANALYTICS_SITE_TAG", "").strip()

    try:
        old = json.loads(OUT.read_text()) if OUT.exists() else {}
    except ValueError:
        print("NOTE data/analytics.json was not valid JSON; starting a new file")
        old = {}
    weeks = {w["week"]: w for w in old.get("weeks", []) if isinstance(w, dict) and w.get("week")}

    today = dt.datetime.now(TZ).date()
    last = today - dt.timedelta(days=today.weekday() + 7)          # Monday of the last complete week
    wanted = [last - dt.timedelta(weeks=i) for i in range(BACKFILL)]
    todo = [m for i, m in enumerate(wanted)
            if m >= MOVED and (i < max(args.weeks, 1) or m.isoformat() not in weeks)]
    if not todo:
        print("No week to fetch: the last complete week started before the account move (%s)." % MOVED)

    state = {"bots": False}
    fetched = 0
    for i, monday in enumerate(todo):                               # newest first
        try:
            node, start, end = fetch_week(token, account, monday, site_tag, state)
        except RuntimeError as e:
            if i == 0:
                print("FAIL week of %s: %s" % (monday, e))
                return 1
            print("NOTE stopped back-filling at the week of %s: %s" % (monday, e))
            break
        weeks[monday.isoformat()] = summarise(node, monday, start, end, not state["bots"])
        if monday == MOVED:
            weeks[monday.isoformat()]["note"] = MOVED_NOTE
        fetched += 1
        w = weeks[monday.isoformat()]
        print("PASS week of %s: %d page views, %d visits" % (monday, w["pageViews"], w["visits"]))

    data = {
        "about": "Weekly totals from Cloudflare Web Analytics for gamsa.au, newest week first. Estimates "
                 "(Cloudflare samples). Totals only: no IP addresses or visitor-level data; entries under "
                 "%d page views are folded into (other). Written by tools/analytics.py." % MIN_VIEWS,
        "site": site_tag and "site tag set by CLOUDFLARE_ANALYTICS_SITE_TAG" or " and ".join(HOSTS),
        "weekStarts": "Monday 00:00 " + TZ_NAME,
        "updated": iso(dt.datetime.now(dt.timezone.utc)),
        "weeks": sorted(weeks.values(), key=lambda w: w["week"], reverse=True)[:KEEP],
    }
    if todo and todo[0].isoformat() in weeks:
        speed_report(weeks[todo[0].isoformat()])
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.dry_run:
        print(text)
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text)
        print("Wrote %s (%d weeks fetched, %d kept)" % (OUT.relative_to(ROOT), fetched, len(data["weeks"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
