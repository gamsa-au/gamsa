#!/usr/bin/env python3
"""Weekly: has anything new appeared on the clinical, policy or supply pages GAMSA relies on?

Added in v19.8 (Ted, 17 Nov 2026: "a news, guidelines, reference scraper for any clinical updates").
For each source page below it collects the link texts, headings and sentences that mention a GAMSA topic
(KEYWORDS), and compares them with data/watch-state.json. Anything not seen before is listed in /tmp/watch.md
and the script prints WATCH_NEW, so the workflow adds it to the open "watch" issue (GitHub emails Ted).
The first run for a page only records a baseline. Pages that do not load are skipped and tried next week.
It never changes the site: a person reads the item and decides whether a page needs updating.
Same manners as pi_check.py: one request at a time, a pause between pages, a time budget. Always exits 0.

Dec 2026 (Ted: "fix the weekly check"): NHMRC, the TGA and the Health Department stall or reset requests from
GitHub's servers (and Cloudflare's), so on 7 Dec only 5 of 10 sites were read. Now:
  - a page that will not load directly is read through the Internet Archive: the script asks the Archive to save
    a fresh copy (its "Save Page Now" service, which those sites let in) and reads that copy, if it is under 8 days old;
  - the TGA is read through its RSS feeds (its old safety alerts page moved), and its shortage alerts are added;
  - government alert emails sent to updates@gamsa.au (filed in the admin inbox by the gamsa-helper Worker) are
    checked for GAMSA topics too, when ADMIN_TOKEN is set;
  - a site that cannot be read either way is listed in /tmp/watch-unread.md and the script prints WATCH_UNREAD,
    so the workflow opens a "watchfail" issue. The other days' runs (--catchup) try only those sites again, and
    the issue closes itself the day every one has been read.

14 Dec 2026 (Ted: "fix the clinical-update watch robot"). A test from GitHub's servers that day showed NHMRC, the TGA
and the Health Department answer every request with the same 2.7 KB "Access Denied" page (their firewall turns GitHub's
addresses away; a different User-Agent changes nothing). That block is deliberate, so the robot does not try to get
round it: it keeps to the two routes those sites leave open (their RSS feeds read through the Internet Archive, and their
email alerts) and now also:
  - checks that what came back is the real page or feed (not a block page or an empty page), and falls back to the
    next Internet Archive copy if it is not;
  - says plainly in every run which way each source was read (direct or archive, and the copy's date);
  - asks a person to check a source by hand when it has been unreadable for HAND_AFTER_DAYS (21) days: it prints
    WATCH_HAND and the workflow opens a "watchhand" issue, repeated about monthly, closed by the daily run once the
    source reads again (WATCH_HANDCLEAR);
  - runs the full pass on the next daily run if the Sunday run was missed, and reports its own crash as a "watchfail".
"""
import collections, datetime as dt, hashlib, html, json, os, pathlib, re, sys, time, traceback, urllib.parse, urllib.robotparser
import requests

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
R = pathlib.Path(__file__).resolve().parents[1]
STATE = R / "data/watch-state.json"
BUDGET = 600  # seconds (Dec 2026: was 300; reading through the Internet Archive takes up to a minute a page)
SITE = "https://gamsa.au"
FRESH_DAYS = 8   # an Internet Archive copy older than this does not count as this week's reading
ARCHIVE_UA = {"User-Agent": "GAMSA-update-watch (+https://gamsa.au; weekly check of public health pages)"}
# Dec 2026: an honest User-Agent that says who is asking and where to read about GAMSA (the sites that answer GitHub at
# all answer this just as they answered the old browser-style one; the ones that block GitHub block both).
UA = {"User-Agent": "Mozilla/5.0 (compatible; GAMSA-update-watch; +https://gamsa.au/about)",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-AU,en;q=0.8"}
HAND_AFTER_DAYS = 21   # unread for this long: a person is asked to check the source by hand
MIN_TEXT, MIN_LINKS = 1500, 8   # a real web page has at least this much text and this many links; a block page has neither

SOURCES = [  # (name, url): listing or guideline pages, Australian sources first
    ("NHMRC under-18 guidelines", "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people"),
    ("NHMRC puberty suppressant advice", "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people/advice-puberty-suppressants"),
    ("AusPATH standards of care", "https://auspath.org.au/standards-of-care/"),
    # Dec 2026: the TGA's RSS feeds (its safety alerts page moved); every item has a title and a link
    ("TGA safety alerts", "https://www.tga.gov.au/feeds/alert/safety-alerts.xml"),
    ("TGA medicine shortage alerts", "https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml"),
    ("TGA news", "https://www.tga.gov.au/feeds/article/news.xml"),
    ("PBS news", "https://www.pbs.gov.au/info/news"),
    # Dec 2026: the Department's own RSS feed of its latest news (its news page holds the same items)
    ("Australian Government health news", "https://www.health.gov.au/news/rss.xml"),
    ("Queensland Government statements", "https://statements.qld.gov.au/"),
    ("RCH gender service", "https://www.rch.org.au/adolescent-medicine/gender-service/"),
    ("UK PATHWAYS trial updates", "https://www.hra.nhs.uk/about-us/news-updates/"),
]

# What counts as relevant, and which gamsa.au pages it may affect, is in watch_topics.py (19 Dec 2026): KEYWORDS is everything
# the robot picks up, CLINICAL is the part that is worth an email (a GAMSA medicine or care topic), the rest is routine.
from watch_topics import CLINICAL, KEYWORDS, ROUTINE_SUBJECT, is_clinical, pages_for, topics_in  # noqa: E402

# Shortage alerts name every medicine in short supply: only GAMSA's own medicines count there, not the word "shortage".
MEDICINES = CLINICAL
STRICT = {"https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml"}
# Alert emails are only listed (in the public issue) when they come from these senders and pass Cloudflare's DMARC check.
ALERT_SENDERS = ("tga.gov.au", "health.gov.au", "nhmrc.gov.au", "pbs.gov.au", "govdelivery.com")


def clean(s):
    s = re.sub(r"(?s)<!\[CDATA\[(.*?)\]\]>", r"\1", str(s or ""))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))).strip()


def feed_items(url, text, words=KEYWORDS):
    """Keyword items in an RSS or Atom feed: each item's title, matched on title and summary."""
    out = {}
    for block in re.findall(r"(?is)<(?:item|entry)\b.*?</(?:item|entry)>", text):
        def tag(name):
            m = re.search(rf"(?is)<{name}\b[^>]*>(.*?)</{name}>", block)
            return clean(m.group(1)) if m else ""
        title = tag("title")
        link = tag("link") or (re.search(r'(?is)<link\b[^>]*href="([^"]+)"', block) or [None, ""])[1]
        if 12 <= len(title) <= 400 and words.search(title + " " + tag("description") + " " + tag("summary")):
            out[hashlib.sha1(title.lower().encode()).hexdigest()[:16]] = (title[:300], urllib.parse.urljoin(url, html.unescape(link)) if link else url)
    return out


def items(url, text):
    """Keyword items on a page: {hash: (short text, link or page url)}."""
    if re.search(r"(?is)^\s*(<\?xml[^>]*>\s*)?<(rss|feed|rdf:RDF)\b", text):
        return feed_items(url, text, MEDICINES if url in STRICT else KEYWORDS)
    t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", text)
    out = {}
    def add(s, link):
        s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
        if 12 <= len(s) <= 400 and KEYWORDS.search(s):
            out[hashlib.sha1(s.lower().encode()).hexdigest()[:16]] = (s[:300], link)
    for href, a in re.findall(r'(?is)<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t):
        add(a, urllib.parse.urljoin(url, html.unescape(href)))
    for h in re.findall(r"(?is)<h[1-4]\b[^>]*>(.*?)</h[1-4]>", t):
        add(h, url)
    body = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(nav|header|footer)\b.*?</\1>", " ", t))
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", html.unescape(body))):
        add(s, url)
    return out

def looks_real(url, text):
    """'' when text looks like the real page or feed; otherwise a plain reason it does not (Dec 2026). The blocked
    sites answer with a 2.7 KB "Access Denied" page that has no links, and a feed that came back with no items
    in it is as good as no feed, so neither counts as having been read."""
    is_feed = bool(re.search(r"(?is)^\s*(<\?xml[^>]*>\s*)?<(rss|feed|rdf:RDF)\b", text))
    if is_feed:
        return "" if re.search(r"(?i)<(item|entry)\b", text) else "an empty feed"
    if url.split("?")[0].endswith(".xml"):
        return "a web page instead of the feed"
    t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", text)
    words = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
    links = len(re.findall(r"(?i)<a\b[^>]*href=", t))
    if len(words) < MIN_TEXT or links < MIN_LINKS:
        return f"a block page or an almost empty page ({len(words)} characters of text, {links} links)"
    return ""


def describe(e):
    """A short plain reason for a failed request."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    return f"HTTP {code}" if code else type(e).__name__


_robots = {}


def robots_allow(url):
    """False only when the site's robots.txt asks robots to stay off this page. A robots.txt that cannot be read
    (the blocked sites turn that away too) counts as allowing it."""
    p = urllib.parse.urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = requests.get(host + "/robots.txt", headers=UA, timeout=(6, 8))
            if r.status_code == 200 and "<html" not in r.text[:500].lower():
                rp.parse(r.text.splitlines())
            else:
                rp = None
        except Exception:
            rp = None
        _robots[host] = rp
    return True if _robots[host] is None else _robots[host].can_fetch("GAMSA-update-watch", url)


def fetch(url):
    """(page text, "direct" or "archive", date of the Internet Archive copy or ""). Direct first, with a short timeout;
    if the site turns GitHub's servers away, or sends back something that is not the real page, read a fresh Internet
    Archive copy instead (Dec 2026). Raises with a plain reason when neither works."""
    if not robots_allow(url):
        raise RuntimeError("its robots.txt asks robots not to read this page")
    try:
        r = requests.get(url, headers=UA, timeout=(8, 15))
        r.raise_for_status()
        bad = looks_real(url, r.text)
        if not bad:
            return r.text, "direct", ""
        why = f"the site sent back {bad}"
    except Exception as e:
        why = f"the site turned GitHub away ({describe(e)})"
    return archive_copy(url, why)


def archive_copy(url, why):
    """Ask the Internet Archive to save the page now ("Save Page Now", which these sites let in), then read that copy.
    If that copy is missing or is not the real page, try the newest good copy the Archive has. Only a copy under
    FRESH_DAYS old counts as this week's reading, and a copy must pass looks_real (14 Dec 2026)."""
    now = dt.datetime.now(dt.timezone.utc)

    def saved():
        try:
            r = requests.get("https://web.archive.org/save/" + url, headers=ARCHIVE_UA, timeout=120, allow_redirects=False)
            m = re.search(r"/web/(\d{14})", r.headers.get("Location", "") + " " + r.headers.get("Content-Location", ""))
            return [m.group(1)] if m else []
        except Exception:
            return []

    def newest_listed():
        for attempt in range(3):
            try:
                rows = requests.get("https://web.archive.org/cdx/search/cdx", headers=ARCHIVE_UA, timeout=60, params={
                    "url": url, "filter": "statuscode:200", "limit": "-1", "output": "json", "fastLatest": "true"}).json()
                return [rows[-1][1]] if len(rows) > 1 else []
            except Exception:
                time.sleep(20)
        return []

    tried, reason = set(), "the Internet Archive has no copy"
    for find in (saved, newest_listed):
        for ts in find():
            if ts in tried:
                continue
            tried.add(ts)
            when = dt.datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
            if (now - when).days > FRESH_DAYS:
                reason = f"the newest Internet Archive copy is from {when:%d %b %Y}"
                continue
            text, err = None, None
            for attempt in range(3):
                try:
                    r = requests.get(f"https://web.archive.org/web/{ts}id_/{url}", headers=ARCHIVE_UA, timeout=60)
                    r.raise_for_status()
                    text = r.text
                    break
                except Exception as e:
                    err = e; time.sleep(20)
            if text is None:
                reason = f"the Internet Archive copy would not load ({describe(err)})"
                continue
            bad = looks_real(url, text)
            if bad:
                reason = f"the Internet Archive copy of {when:%d %b} is {bad}"
                continue
            return text, "archive", f"{when:%Y-%m-%d}"
    raise RuntimeError(f"{why}, and {reason}")


ACK_FILE = pathlib.Path("/tmp/watch-ack.json")   # ids of alert emails to mark as reported once their issue exists
SENDER_NAMES = (("tgamail.health.gov.au", "TGA email alert"), ("tga.gov.au", "TGA email alert"), ("pbs.gov.au", "PBS email alert"), ("healthupdates.net.au", "Health Dept email alert"),
                ("health.gov.au", "Health Dept email alert"), ("nhmrc.gov.au", "NHMRC email alert"), ("govdelivery.com", "Government email alert"))
Item = collections.namedtuple("Item", "source text link detail")   # detail: lines quoted from an email


def sender_name(dom):
    return next((n for d, n in SENDER_NAMES if dom == d or dom.endswith("." + d)), f"Email alert from {dom}")


def short_source(name):
    """A short name for an issue title."""
    for start, short in (("NHMRC", "NHMRC"), ("TGA", "TGA"), ("PBS", "PBS"), ("AusPATH", "AusPATH"), ("Australian Government", "Health Dept"),
                         ("Queensland", "Qld Govt"), ("RCH", "RCH"), ("UK ", "UK HRA")):
        if name.startswith(start):
            return short + (" email" if name.endswith("email alert") else "")
    return name.replace(" alert", "")


def hit_lines(body, limit=12):
    """Up to `limit` short quotes from an email body: the lines that name a GAMSA medicine or care topic."""
    out = []
    for line in str(body or "").splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        m = CLINICAL.search(line)
        if not m or len(line) < 12:
            continue
        a, z = max(0, m.start() - 90), min(len(line), m.end() + 150)
        snip = ("..." if a else "") + line[a:z].strip() + ("..." if z < len(line) else "")
        if snip not in out:
            out.append(snip)
        if len(out) >= limit:
            break
    return tuple(out)


def alert_emails():
    """New government alert emails sent to updates@gamsa.au, as Items for those about GAMSA topics (subjects and short quotes
    only: the issue is public). They are NOT marked as reported here: the workflow does that with --ack once the issue exists
    (19 Dec 2026), so an alert is never lost if opening the issue fails. Runs every day, not only on Sundays."""
    token = os.environ.get("ADMIN_TOKEN", "").strip()
    if not token:
        print("watch: alert emails not read (no ADMIN_TOKEN set)"); return []
    auth = {"Authorization": f"Bearer {token}"}
    try:
        r = requests.get(f"{SITE}/api/admin", params={"list": "mail", "kind": "alert", "new": "1"}, headers=auth, timeout=30)
        if r.status_code == 400:
            print("watch: alert emails not read (this site version has no mail list)"); return []
        r.raise_for_status()
        rows = r.json().get("mail", [])
    except Exception as e:
        print(f"watch: could not read alert emails ({type(e).__name__})"); return []
    out = []
    for m in rows:
        dom = str(m.get("from_addr", "")).rsplit("@", 1)[-1].lower()
        trusted = any(dom == d or dom.endswith("." + d) for d in ALERT_SENDERS) and "dmarc=pass" in str(m.get("auth") or "")
        subject = clean(m.get("subject"))
        if not (trusted and subject):
            continue
        body = str(m.get("body") or "")
        lines = hit_lines(body)
        if is_clinical(subject) or (lines and not ROUTINE_SUBJECT.search(subject)):
            out.append(Item(sender_name(dom), subject[:300], f"{SITE}/admin?show=mail", lines))
        elif KEYWORDS.search(subject + " " + body[:5000]):
            out.append(Item(sender_name(dom), subject[:300], f"{SITE}/admin?show=mail", ()))
    if rows:
        ACK_FILE.write_text(json.dumps([int(m["id"]) for m in rows]))
        print("WATCH_ACK")
    return out


def ack_alerts():
    """Mark the alert emails read by the last run as reported (run by the workflow after the issue was opened)."""
    token = os.environ.get("ADMIN_TOKEN", "").strip()
    if not token or not ACK_FILE.exists():
        print("watch: no alert emails to mark as reported"); return
    ids = json.loads(ACK_FILE.read_text())
    try:
        requests.post(f"{SITE}/api/admin", json={"action": "mailack", "ids": ids}, headers={"Authorization": f"Bearer {token}"}, timeout=30).raise_for_status()
        ACK_FILE.unlink()
        print(f"watch: marked {len(ids)} alert emails as reported")
    except Exception as e:
        print(f"watch: could not mark alert emails as reported ({type(e).__name__}); they will be read again tomorrow")


def split_items(new):
    """(clinical, routine): an item is clinical when it, or the lines quoted from its email, name a GAMSA medicine or care topic."""
    clinical, routine = [], []
    for it in new:
        (clinical if is_clinical(it.text + " " + " ".join(it.detail)) else routine).append(it)
    return clinical, routine


def link_pages(pages):
    return ", ".join(f"[{name}]({SITE}{path})" for path, name in pages)


def issue_title(clinical):
    """The subject Ted sees in his inbox: CLINICAL UPDATE: <sources> – check <topics> page(s)."""
    sources, labels = [], []
    for it in clinical:
        if short_source(it.source) not in sources:
            sources.append(short_source(it.source))
        for t in topics_in(it.text + " " + " ".join(it.detail)):
            if t[1] not in labels:
                labels.append(t[1])
    more = lambda xs: ", ".join(xs[:3]) + (f" +{len(xs) - 3} more" if len(xs) > 3 else "")
    return f"CLINICAL UPDATE: {more(sources)} – check {more(labels)} page{'' if len(labels) == 1 else 's'}"[:140]


def clinical_body(clinical, routine, today):
    """The issue text: what was found, which gamsa.au pages it may affect, what to do."""
    allpages, seen = [], set()
    for it in clinical:
        for pg in pages_for(it.text + " " + " ".join(it.detail), it.source):
            if pg[0] not in seen:
                seen.add(pg[0]); allpages.append(pg)
    lines = [f"**New clinical updates found on {today:%d %b %Y}.** Each item below names a GAMSA medicine or care topic. "
             "Read the link, then decide whether the pages listed need changing (job 12 in the handover guide).", "",
             "**Pages that may need a look:** " + (link_pages(allpages) or "none worked out; read the items"), "", "**Found:**"]
    for it in clinical[:40]:
        lines.append(f"- **{it.source}**: {it.text} ([open]({it.link}))")
        pg = pages_for(it.text + " " + " ".join(it.detail), it.source)
        if pg and len(clinical) > 1:   # with one item, the "Pages that may need a look" line above already says it
            lines.append(f"  - May affect: {link_pages(pg)}")
        lines += [f'  - From the email: "{d}"' for d in it.detail[:2]]
        if len(it.detail) > 2:
            lines.append(f"  - ...and {len(it.detail) - 2} more mentions in the email")
    if len(clinical) > 40:
        lines.append(f"- ...and {len(clinical) - 40} more")
    lines += ["", "**What to do:**", "1. Open each link and read what changed.",
              "2. If a GAMSA page now says something out of date or wrong, change it (job 13), with a source for every clinical fact.",
              "3. Close this issue with a one-line comment: what you changed, or \"Read, nothing to change\"."]
    if routine:
        lines += ["", f"<details><summary>Also seen, routine (only a general word matched, probably nothing to do): {len(routine)}</summary>", ""]
        lines += [f"- **{it.source}**: {it.text} ([open]({it.link}))" for it in routine[:10]]
        if len(routine) > 10:
            lines.append(f"- ...and {len(routine) - 10} more")
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"


def hand_list(state, today=None):
    """Sources a person should read by hand: (name, url, last good read or ""), for any source that has gone
    HAND_AFTER_DAYS days or more without a good read (counted from its first failed try if it was never read)."""
    today = today or dt.date.today()
    out = []
    for name, url in SOURCES:
        last = state.get(url, {}).get("checked", "")
        since = last or state.get("_firstFailed", {}).get(url, "")
        if since and (today - dt.date.fromisoformat(since)).days >= HAND_AFTER_DAYS:
            out.append((name, url, last))
    return out


def main(catchup=False, today=None):
    """Weekly (Sunday): every source. With catchup (the other days, Dec 2026): only the sources the last weekly run
    could not read; once all are read it prints WATCH_ALLREAD, so the "watchfail" issue closes the same day.
    If the Sunday run was missed (no weekly run for over 7 days), the catchup run does the full weekly pass instead.
    Every run, weekly or not, also reads the government alert emails (19 Dec 2026: they used to wait for Sunday)."""
    today = today or dt.date.today()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state.setdefault("_firstFailed", {})
    for k in [k for k in state if k.startswith("http") and k not in {u for _, u in SOURCES}]:
        del state[k]   # a source that was dropped or changed address (Dec 2026: Health news moved to its RSS feed)
    start, new, skipped, via, report = time.time(), [], [], [], []
    todo = sorted(SOURCES, key=lambda s: state.get(s[1], {}).get("checked", ""))
    last = state.get("_lastWeekly", "")
    if catchup and (not last or (today - dt.date.fromisoformat(last)).days > 7):
        print(f"watch: the weekly check has not run since {last or 'ever'}, so this run does the full pass")
        catchup = False
    if catchup:
        todo = [s for s in todo if state.get(s[1], {}).get("checked", "") < last]
        if not todo:
            print("watch: nothing to catch up")
    else:
        state["_lastWeekly"] = today.isoformat()
        STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    for name, url in todo:
        if time.time() - start > BUDGET:
            skipped.append((name, url, "out of time")); continue
        try:
            text, how, copy = fetch(url)
        except Exception as e:
            reason = str(e)[:240] or type(e).__name__
            skipped.append((name, url, reason))
            state["_firstFailed"].setdefault(url, today.isoformat())
            STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
            report.append(f"| {name} | **not read** | {reason} |")
            time.sleep(2); continue
        if how == "archive":
            via.append(f"{name} (copy of {copy})")
        found = items(url, text)
        report.append(f"| {name} | {'direct' if how == 'direct' else 'Internet Archive copy of ' + copy} | {len(found)} matching items, {len(text) // 1024} KB |")
        old = state.get(url)
        if old is not None:
            seen = set(old.get("seen", []))
            for k, (s, link) in found.items():
                if k not in seen:
                    new.append(Item(name, s, link, ()))
            seen |= set(found)
        else:
            seen = set(found)
        state[url] = {"name": name, "checked": today.isoformat(), "seen": sorted(seen)[-3000:], "how": how, "copy": copy}
        state["_firstFailed"].pop(url, None)
        STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
        time.sleep(3)
    new += alert_emails()
    clinical, routine = split_items(new)
    pathlib.Path("/tmp/watch.md").unlink(missing_ok=True)
    if clinical:
        extra = []
        if via:
            extra += ["", "Read through the Internet Archive (the site turns GitHub's servers away): " + "; ".join(via)]
        if skipped:
            extra += ["", "Not checked this time (tried again tomorrow): " + "; ".join(f"{n} ({why})" for n, _, why in skipped)]
        pathlib.Path("/tmp/watch.md").write_text(clinical_body(clinical, routine, today) + "\n".join(extra) + "\n")
        pathlib.Path("/tmp/watch-title.txt").write_text(issue_title(clinical) + "\n")
    print(f"watch: {len(clinical)} clinical, {len(routine)} routine, {len(via)} read through the Internet Archive, {len(skipped)} not read")
    for n, _, why in skipped: print(f"watch: not read: {n}: {why}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and (report or new):   # shown on the run's page; no email
        with open(summary, "a") as f:
            if report:
                f.write(f"### Clinical and policy update check, {today:%d %b %Y}\n\n| Source | How it was read | Result |\n| --- | --- | --- |\n" + "\n".join(report) + "\n")
            if new:
                f.write("\n**Found:**\n" + "\n".join(f"- {'CLINICAL' if it in clinical else 'routine'}: {it.source}: {it.text}" for it in new) + "\n")
    if clinical: print("WATCH_NEW")
    hand = hand_list(state, today)
    if hand:
        pathlib.Path("/tmp/watch-hand.md").write_text("\n".join([
            f"The update check has not been able to read these sources for {HAND_AFTER_DAYS} days or more. Please look at each one by hand now, "
            "and then once a month (this issue reminds you):", "",
            *[f"- **{n}**: {u} (last read by the robot: {last or 'never'})" for n, u, last in hand], "",
            "What to look for: anything new that mentions puberty blockers, hormones, a medicine GAMSA covers, a shortage, or gender care. "
            "If you find something, handle it as a \"watch\" item (job 12 in the handover guide). "
            "When you have looked, write \"checked\" in a comment here; the next reminder comes a month later. "
            "This issue closes itself the day the robot can read every source again."]) + "\n")
        print("WATCH_HAND")
    else:
        print("WATCH_HANDCLEAR")
    if catchup:
        if not skipped: print("WATCH_ALLREAD")   # still unread: say nothing new (no daily comment, no email)
        return
    if not skipped: print("WATCH_ALLREAD")   # (a full pass run on a daily run, after a missed Sunday, closes the issue too)
    if skipped:
        pathlib.Path("/tmp/watch-unread.md").write_text("\n".join([
            f"The weekly update check ({today:%d %b %Y}) could not read these sites, directly or through the Internet Archive:", "",
            *[f"- **{n}**: {why}. Look at it by hand: {u}" for n, u, why in skipped], "",
            "Their email alerts (sent to updates@gamsa.au) still reach the admin inbox if you are subscribed. "
            "The daily run tries these sites again, and this issue closes itself as soon as every one has been read. "
            f"If one stays unreadable for {HAND_AFTER_DAYS} days, a separate \"watchhand\" issue asks a person to check it by hand each month."]) + "\n")
        print("WATCH_UNREAD")

if __name__ == "__main__":
    if "--ack" in sys.argv[1:]:
        ack_alerts(); sys.exit(0)
    weekly = "--catchup" not in sys.argv[1:]
    try:
        main(catchup=not weekly)
    except Exception as e:
        traceback.print_exc()
        print("watch failed:", e)
        if weekly:   # a crash must not look like a quiet week: it opens the "watchfail" issue too
            run = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', 'gamsa-au/gamsa')}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
            pathlib.Path("/tmp/watch-unread.md").write_text(
                f"The weekly update check itself stopped with an error ({type(e).__name__}: {str(e)[:200]}), so no source was checked this week. "
                f"The details are in the run: {run}\n\nThis needs a developer (section 7 of the handover guide). Until then, check the sources by hand: see the list under "
                "\"How GAMSA spots clinical updates\" in the guide. The next daily run tries again.\n")
            print("WATCH_UNREAD")
    sys.exit(0)
