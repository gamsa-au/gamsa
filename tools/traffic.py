#!/usr/bin/env python3
"""Visits and page views per day, from Cloudflare Web Analytics into the site's database (Dec 2026).

Run every 3 hours by .github/workflows/traffic.yml; read by gamsa.au/admin/traffic. Reads these environment
variables (GitHub secrets that other robots already use):
  CLOUDFLARE_ANALYTICS_TOKEN  read-only: Account > Account Analytics > Read (Weekly analytics)
  CLOUDFLARE_API_TOKEN        Account > D1 > Edit (Monthly backup)
  CLOUDFLARE_ACCOUNT_ID       the Cloudflare account ID
If one is missing it prints "... not set, skipping" and exits 0.

Why every 3 hours and not once a week: Cloudflare gives exact figures for the last few days only. Later it answers with
a rounded sample (tens), so each day is saved while it is fresh. Each run saves today, yesterday and the day before, plus
any earlier day since the account move that was never saved or whose lists do not add up. Exact figures are never replaced
by rounded ones.

What it saves, per Adelaide day: the totals, and the same totals per page, outside website, country and kind of device.
No IP addresses, browsers or anything per visitor is asked for. Kept in the private database, never in the repository.

Options: --dry-run   print the rows instead of saving them
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

import analytics as wa

FRESH = 3       # days re-read on every run: today, yesterday and the day before
BACKFILL = 10   # how far back a day that was never saved is still looked for
TOP = 60        # rows kept per list and day
MOVED = dt.date(2026, 12, 15)   # first whole day counted in GAMSA's own Cloudflare account
WRANGLER = pathlib.Path(__file__).resolve().parent.parent / "workers" / "helper" / "wrangler.toml"
KINDS = {"page": ("requestPath", wa.SAFE_PATH), "from": ("refererHost", wa.SAFE_HOST),
         "country": ("countryName", wa.SAFE_COUNTRY), "device": ("deviceType", re.compile(r"^[a-z]{1,20}$"))}

QUERY = ("query ($account: string!) { viewer { accounts(filter: {accountTag: $account}) {\n"
         "  total: rumPageloadEventsAdaptiveGroups(filter: %(f)s, limit: 1) { count sum { visits } avg { sampleInterval } }\n"
         + "\n".join("  %s: rumPageloadEventsAdaptiveGroups(filter: %%(f)s, limit: %d, orderBy: [count_DESC]) "
                     "{ count sum { visits } avg { sampleInterval } dimensions { %s } }" % ("k_" + k, TOP, dim) for k, (dim, _) in KINDS.items())
         + "\n} } }")

TABLE = ("CREATE TABLE IF NOT EXISTS traffic (day TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, "
         "views INTEGER NOT NULL DEFAULT 0, visits INTEGER NOT NULL DEFAULT 0, est INTEGER NOT NULL DEFAULT 0, "
         "PRIMARY KEY (day, kind, key))")
SAVE = ("INSERT INTO traffic (day, kind, key, views, visits, est) SELECT json_extract(value,'$[0]'), json_extract(value,'$[1]'), "
        "json_extract(value,'$[2]'), json_extract(value,'$[3]'), json_extract(value,'$[4]'), json_extract(value,'$[5]') "
        "FROM json_each(?1) WHERE true ON CONFLICT (day, kind, key) DO UPDATE SET views = excluded.views, "
        "visits = excluded.visits, est = excluded.est")
# A list that was read again replaces the saved one whole, so a line that is no longer in it goes.
TRIM = ("DELETE FROM traffic WHERE day || '|' || kind IN (SELECT json_extract(value,'$[0]') || '|' || json_extract(value,'$[1]') "
        "FROM json_each(?1)) AND day || '|' || kind || '|' || key NOT IN (SELECT json_extract(value,'$[0]') || '|' || "
        "json_extract(value,'$[1]') || '|' || json_extract(value,'$[2]') FROM json_each(?1))")
CLEAR = "DELETE FROM traffic WHERE est = 1 AND day IN (SELECT value FROM json_each(?1))"
# Days with a list that adds up to more views than the day had: a rounded list was saved beside an exact total.
WRONG = ("SELECT DISTINCT t.day FROM (SELECT day, kind, SUM(views) AS n FROM traffic WHERE kind IN ('page', 'country', 'device') "
         "AND est = 0 GROUP BY day, kind) t JOIN traffic s ON s.day = t.day AND s.kind = 'total' WHERE t.n > s.views")


def rounded(row):
    return ((row.get("avg") or {}).get("sampleInterval") or 1) > 1


def rows_of(node, day):
    """One day's answer from Cloudflare as rows [day, kind, key, views, visits, est]; [] when it has no total.

    Cloudflare decides list by list whether to round, so a rounded list can come beside an exact total. Such a list is
    left out: what is saved stays, and the next run asks again."""
    total = (node.get("total") or [None])[0]
    if not total:
        return []
    est = 1 if rounded(total) else 0
    out = [[day, "total", "", wa.num(total), wa.num(total, True), est]]
    for kind, (dim, ok) in KINDS.items():
        rows = node.get("k_" + kind) or []
        if not est and any(rounded(row) for row in rows):
            print("NOTE %s: the %s list came rounded; left out this time" % (day, kind))
            continue
        for row in rows:
            key = str((row.get("dimensions") or {}).get(dim) or "").strip()
            if kind == "from":
                key = key.lower()
                if key in wa.HOSTS:
                    continue        # moving about inside the site is not a new visit
                if not key:
                    out.append([day, kind, "", wa.num(row), wa.num(row, True), est])
                    continue
            if ok.match(key):
                out.append([day, kind, key, wa.num(row), wa.num(row, True), est])
    return out


def fetch_day(token, account, day, site_tag):
    start = dt.datetime.combine(day, dt.time(0), wa.TZ)
    end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0), wa.TZ)
    resp = wa.post(token, {"query": QUERY % {"f": wa.gql_filter(start, end, site_tag, False)}, "variables": {"account": account}})
    errs = wa.errors_of(resp)
    accounts = ((resp.get("data") or {}).get("viewer") or {}).get("accounts") or []
    if errs or not accounts:
        raise RuntimeError("; ".join(errs)[:400] or "no account in the answer (check CLOUDFLARE_ACCOUNT_ID)")
    return rows_of(accounts[0], day.isoformat())


def database_id():
    return re.search(r'database_id\s*=\s*"([0-9a-f-]{36})"', WRANGLER.read_text()).group(1)


def d1(token, account, sql, params=()):
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4/accounts/%s/d1/database/%s/query" % (account, database_id()),
        data=json.dumps({"sql": sql, "params": list(params)}).encode(), method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "gamsa-traffic"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())["result"][0].get("results") or []
    except urllib.error.HTTPError as e:
        raise RuntimeError("HTTP %s from the database: %s" % (e.code, e.read().decode(errors="replace")[:300]))
    except urllib.error.URLError as e:
        raise RuntimeError("could not reach the database: %s" % e.reason)


def saving(rows):
    """The database steps that save these rows, in order."""
    text = json.dumps(rows)
    return [(CLEAR, [json.dumps(sorted({r[0] for r in rows}))]), (SAVE, [text]), (TRIM, [text])]


def days_to_read(today, saved, wrong=()):
    """Newest first: the fresh days always, then earlier days that have no saved total or do not add up."""
    out = [today - dt.timedelta(days=i) for i in range(FRESH)]
    out += [d for d in (today - dt.timedelta(days=i) for i in range(FRESH, BACKFILL)) if d.isoformat() not in saved or d.isoformat() in wrong]
    return [d for d in out if d >= MOVED]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    env = {n: os.environ.get(n, "").strip() for n in ("CLOUDFLARE_ANALYTICS_TOKEN", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")}
    missing = [n for n, v in env.items() if not v]
    if missing:
        print("Secret(s) %s not set, skipping. Nothing was saved." % ", ".join(missing))
        return 0
    read, write, account = env.values()
    site_tag = os.environ.get("CLOUDFLARE_ANALYTICS_SITE_TAG", "").strip()
    try:
        if not args.dry_run:
            d1(write, account, TABLE)
        saved = {} if args.dry_run else {
            r["day"]: r["est"] for r in d1(write, account, "SELECT day, est FROM traffic WHERE kind = 'total'")}
        wrong = set() if args.dry_run else {r["day"] for r in d1(write, account, WRONG)}
        rows = []
        for day in days_to_read(dt.datetime.now(wa.TZ).date(), saved, wrong):
            got = fetch_day(read, account, day, site_tag)
            key = day.isoformat()
            if not got:
                print("NOTE %s: Cloudflare has no figures" % key)
            elif got[0][5] and key in saved:
                print("NOTE %s: only a rounded figure now; keeping what is saved" % key)
            else:
                rows += got
                print("PASS %s: %d page views, %d visits%s" % (key, got[0][3], got[0][4], " (rounded)" if got[0][5] else ""))
        if args.dry_run:
            print(json.dumps(rows))
        elif rows:
            for sql, params in saving(rows):
                d1(write, account, sql, params)
            print("Saved %d rows" % len(rows))
    except RuntimeError as e:
        print("FAIL %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
