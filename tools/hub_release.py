#!/usr/bin/env python3
"""Writes each release into the GAMSA hub by itself, with no AI (Jan 2027).

Run by .github/workflows/live.yml once the live check has passed. Before this, Claude wrote these notes by hand.
It reads what reached main since the last note (the titles of the merged pull requests, and the new lines in
content/changes.json) and adds one note for each to the hub's database:
  meta/status   History > Releases, the live version, the last release and the last check
  meta/release  the version and its one-line summary
  meta/plan     "Done so far" on What's coming. The plan itself and the to-do list are never touched.
Robots' own commits (data updates, weekly figures) get no note. A release that the live check undid gets one note saying so.

Safe to run again: a release that already has a note, written by a person or by this robot, is not added twice. A change
that does not alter the site (only a robot or a paper) starts no live check, so it is noted after the next daily data
update. Every change to the hub is logged in hub_log with the page as it was before, like any other hub change.

Needs two secrets that other robots already use: CLOUDFLARE_API_TOKEN (Account > D1 > Edit) and CLOUDFLARE_ACCOUNT_ID.
If one is missing it prints "... not set, skipping" and exits 0.

Options: --dry-run   print the notes instead of saving them (reads nothing from the database)
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

import analytics as wa
import traffic

ROOT = pathlib.Path(__file__).resolve().parent.parent
START = "17dac42bd2cbfec13f10dfa2eadbcc8d3f05e077"   # PR 125, 30 Dec 2026: the last release noted by hand
KEEP_HISTORY, KEEP_SUMMARY, KEEP_DONE = 60, 20, 15   # older notes leave the page; hub_log and gamsa.au/changes keep them
BOTS = re.compile(r"\[bot\]$|^site-bot$")
UNDO = re.compile(r"^Undo release: .* as it was at ([0-9a-f]{7,40})")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def clip(text, most):
    """Whole sentences up to `most` letters; a first sentence that is longer is cut at a word."""
    text = " ".join(str(text).split())
    if len(text) <= most:
        return text
    cut = text[:most + 1]
    ends = [m.end() for m in re.finditer(r"[.!?][\"”’)]?(?= )", cut)]
    return cut[:ends[-1]] if ends else cut[:cut.rfind(" ")].rstrip(",;:") + "..."


def commits(since, until="HEAD"):
    """What reached main after `since`, oldest first."""
    out = git("log", "--first-parent", "--reverse", "--format=%H%x1f%P%x1f%ct%x1f%an%x1f%s%x1f%b%x1e", "%s..%s" % (since, until))
    rows = []
    for raw in out.split("\x1e"):
        if not raw.strip():
            continue
        sha, parents, when, who, subject, body = raw.strip("\n").split("\x1f")
        day = dt.datetime.fromtimestamp(int(when), wa.TZ).date().isoformat()
        rows.append({"sha": sha, "parent": parents.split(" ")[0], "day": day, "who": who, "subject": subject, "body": body.strip()})
    return rows


def changes_at(sha):
    """The site's own list of changes as it was at a commit, newest first. If a typo made the file unreadable there, the
    copy before it, so the fix that follows does not look like a whole list of new releases."""
    text = git("show", "%s:content/changes.json" % sha)
    try:
        return json.loads(text)
    except ValueError:
        return changes_at(sha + "~1")


def new_entries(commit):
    """The lines this commit added to the site's own list of changes."""
    key = lambda e: (e.get("date"), e.get("version"))
    before = {key(e) for e in changes_at(commit["parent"])}
    return [e for e in changes_at(commit["sha"]) if key(e) not in before]


def title_and_pr(commit):
    subject, pr = commit["subject"], None
    m = re.match(r"(.*) \(#(\d+)\)$", subject)
    if m:
        subject, pr = m.group(1), int(m.group(2))
    else:
        m = re.match(r"Merge pull request #(\d+) from ", subject)
        if m:
            subject, pr = (commit["body"].splitlines() or ["Pull request " + m.group(1)])[0], int(m.group(1))
    return subject.strip(), pr


def notes(rows, entries=new_entries):
    """One note for each change a person released, oldest first."""
    out = []
    for c in rows:
        undone = UNDO.match(c["subject"])
        if undone:
            at = [i for i, x in enumerate(rows) if x["sha"].startswith(undone.group(1))]
            cut = {x["sha"] for x in rows[at[0] + 1 if at else 0:rows.index(c)]}
            bad = [n for n in out if n["sha"] in cut]
            out = [n for n in out if n["sha"] not in cut]
            what = "; ".join("%s%s" % (n["title"], " (%s)" % n["ref"] if n["ref"] else "") for n in bad)
            out.append({"sha": c["sha"], "day": c["day"], "version": "", "ref": c["sha"][:7], "ok": False, "title": "Release undone",
                        "text": "Pages did not load after a release, so the live check put gamsa.au back as it was."
                                + (" Undone: %s. It needs fixing before it is released again." % what if what else "")})
            continue
        title, pr = title_and_pr(c)
        if BOTS.search(c["who"]):
            if not pr:
                continue    # a data update or the weekly figures
            title, text = "Robot parts updated", "A routine update to the outside parts the robots use. No change to the pages."
        else:
            text = ""
        ref = "PR %d" % pr if pr else c["sha"][:7]
        new = entries(c)
        title = re.sub(r"^v\d[\d.]*:\s*|\s*\(v\d[\d.]*\)$", "", title)
        title = title[:1].upper() + title[1:]
        if not new:
            out.append({"sha": c["sha"], "day": c["day"], "version": "", "ref": ref, "ok": True, "title": title, "text": text})
        for e in reversed(new):     # the list is newest first
            out.append({"sha": c["sha"], "day": c["day"], "version": "v" + str(e.get("version") or "").lstrip("v") if e.get("version") else "",
                        "ref": ref, "ok": True, "title": title, "text": e.get("text") or ""})
    return out


def has(text, ref):
    return bool(re.search(r"\b%s\b" % re.escape(ref), text))


def add_status(doc, found, head, live, today):
    old = doc.get("history") or []
    fresh = [n for n in found if not any(has("%s %s" % (h.get("v"), h.get("t")), n["ref"]) or
                                         (n["version"] and str(h.get("v") or "").split(" ")[0] == n["version"]) for h in old)]
    lines = []
    for n in fresh:
        said = clip(n["text"], 420)
        tail = "%s. %s" % (n["ref"] if n["ref"].startswith("PR") else "Commit " + n["ref"],
                           "Live check passed." if n["ok"] else "The live check passes again.")
        lines.append({"d": n["day"], "s": "ok" if n["ok"] else "bad", "v": n["version"] + " live" if n["version"] else clip(n["title"], 120),
                      "t": " ".join(x for x in (said, tail) if x)})
    doc = {**doc, "history": (lines[::-1] + old)[:KEEP_HISTORY], "noted_to": head}
    if fresh:
        doc["last_check"] = {"date": today, "ok": True, "result": "%s: live check passed." % (live or "Latest change")}
        doc["source"] = "Filled in by the live check robot after each release"
    versions = [n for n in fresh if n["version"]]
    if versions:
        n = versions[-1]
        doc["last_release"] = {"date": n["day"], "version": n["version"], "note": "%s live (%s): %s." % (n["version"], n["ref"], n["title"].rstrip("."))}
    if live and (doc.get("live") or {}).get("version") != live:
        doc["live"] = {"date": versions[-1]["day"] if versions else today, "version": live}
    return doc, [x["v"] for x in lines]


def add_release(doc, found, head, live, today):
    old = doc.get("summary") or []
    fresh = [n for n in found if n["version"] and not any(str(s).startswith(n["version"] + ":") for s in old)]
    lines = ["%s: %s (%s)" % (n["version"], n["title"].rstrip("."), n["ref"]) for n in fresh]
    bare = (live or "").lstrip("v")
    if not lines and (not bare or str(doc.get("version") or "").lstrip("v") == bare):
        return doc, []
    doc = {**doc, "summary": (lines[::-1] + old)[:KEEP_SUMMARY], "version": bare, "state": "live",
           "checks": "%s: the live check passed on %s." % (live, day_words(today))}
    if fresh:
        doc["built"] = fresh[-1]["day"]
    return doc, lines or ["version " + bare]


def add_plan(doc, found, head, live, today):
    old = doc.get("done") or []
    fresh = [n for n in found if n["ok"] and not any(has(str(d.get("text")), n["ref"]) or
                                                     (n["version"] and has(str(d.get("text")), n["version"])) for d in old)]
    lines = [{"when": day_words(n["day"], False), "text": "%s (%s)" % (clip(n["title"], 160).rstrip("."), ", ".join(x for x in (n["version"], n["ref"]) if x))}
             for n in fresh]
    return ({**doc, "done": (old + lines)[-KEEP_DONE:]} if lines else doc), [x["text"] for x in lines]


def day_words(day, year=True):
    d = dt.date.fromisoformat(day)
    return "%d %s" % (d.day, d.strftime("%b %Y" if year else "%b"))


def query(token, account, steps):
    """Runs the steps in one go (all or nothing). Cloudflare is asked up to 3 times."""
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4/accounts/%s/d1/database/%s/query" % (account, traffic.database_id()),
        data=json.dumps({"batch": [{"sql": s, "params": list(p)} for s, p in steps]}).encode(), method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "gamsa-hub-release"})
    for left in (2, 1, 0):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return [(x.get("results") or [], (x.get("meta") or {}).get("changes", 0)) for x in json.loads(r.read().decode())["result"]]
        except urllib.error.HTTPError as e:
            why = "HTTP %s from the database: %s" % (e.code, e.read().decode(errors="replace")[:300])
            if e.code < 500 and e.code != 429:
                break
        except (urllib.error.URLError, TimeoutError) as e:
            why = "could not reach the database: %s" % getattr(e, "reason", e)
        if left:
            time.sleep(10)
    raise RuntimeError(why)


READ = "SELECT data, version FROM hub_docs WHERE coll = 'meta' AND id = ?1"
SAVE = "UPDATE hub_docs SET data = ?1, version = version + 1, updated = ?2 WHERE coll = 'meta' AND id = ?3 AND version = ?4"
# only when the line above changed a row, like writeDoc in functions/_lib/hubstore.js
KEEP = ("INSERT INTO hub_log (at, who, coll, doc, op, before, patch) SELECT ?1, 'robot', 'meta', ?2, 'set', ?3, ?4 WHERE changes() > 0")


def save(ask, doc_id, change):
    """Reads one hub page, changes it and saves it. If someone saved it meanwhile, it starts again from their copy."""
    for _ in range(3):
        rows = ask([(READ, [doc_id])])[0][0]
        if not rows:
            raise RuntimeError("the hub has no meta/%s" % doc_id)
        before = rows[0]["data"]
        old = json.loads(before)
        new, added = change(old)
        if new == old:
            return []
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        new["updated_at"] = now
        text = json.dumps(new, ensure_ascii=False, separators=(",", ":"))
        done = ask([(SAVE, [text, now, doc_id, rows[0]["version"]]),
                    (KEEP, [now, doc_id, before, json.dumps({"added": added}, ensure_ascii=False)])])
        if done[0][1]:
            return added
    raise RuntimeError("meta/%s kept changing while it was being saved" % doc_id)


def is_ancestor(sha):
    return bool(re.fullmatch(r"[0-9a-f]{40}", str(sha))) and subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True).returncode == 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--since", help="with --dry-run: start after this commit")
    args = ap.parse_args(argv)
    if args.dry_run:
        print(json.dumps(notes(commits(args.since or START)), indent=1, ensure_ascii=False))
        return 0
    token, account = (os.environ.get(n, "").strip() for n in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"))
    if not token or not account:
        print("CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID not set, skipping. The hub was not changed.")
        return 0
    ask = lambda steps: query(token, account, steps)
    try:
        rows = ask([(READ, ["status"])])[0][0]
        if not rows:
            raise RuntimeError("the hub has no meta/status")
        since = json.loads(rows[0]["data"]).get("noted_to")
        since = next((s for s in (since, START) if is_ancestor(s)), None)
        if not since:
            raise RuntimeError("the last noted commit is not in this copy of the history (is fetch-depth still 0?)")
        head = git("rev-parse", "HEAD").strip()
        found = notes(commits(since))
        newest = (changes_at("HEAD") or [{}])[0].get("version")
        live = "v" + str(newest).lstrip("v") if newest else ""
        today = dt.datetime.now(wa.TZ).date().isoformat()
        # status last: it holds how far the notes have got, so a run that stops half-way is finished by the next one
        for doc_id, add in (("release", add_release), ("plan", add_plan), ("status", add_status)):
            for line in save(ask, doc_id, lambda doc: add(doc, found, head, live, today)):
                print("PASS %s: %s" % (doc_id, line))
        print("The hub is up to date: %s, %d change(s) since the last note" % (live, len(found)))
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print("FAIL %s %s" % (e, (getattr(e, "stderr", "") or "").strip()))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
