#!/usr/bin/env python3
"""Daily inbox check: new feedback messages, pending pharmacist registrations and new patient sightings.

Reads /api/admin with ADMIN_TOKEN sent in the Authorization header (v19: never in a URL), compares with
data/inbox-state.json,
writes an issue body to /tmp/inbox.md when there is anything new, and updates the
state file. Prints INBOX_NEW when an issue should be opened. With no token it does nothing.
Exits 1 when the site could not be read (FAIL_DAYS days in a row also opens the issue), so the run shows it.

Privacy: the repository is public, so the issue body, the title, the log and the committed state file hold
counts and row ids only: never a message, email, name, AHPRA number, pharmacy, suburb or note. The links in the
issue open the admin page (https://gamsa.au/admin?feedback=ID …) with ids only; Ted signs in there with his email
address (Cloudflare Access) and acts on each item with a button. Pending pharmacists have no id, so the state file keeps a
keyed hash of the registration number (HMAC with ADMIN_TOKEN), which cannot be turned back into the number.

B-08 (v19.4): with TIDY=run (the monthly run on the 1st) it also calls the 12-month clean-up (/api/admin action
"tidy"): a dry-run count first, then the clean-up; TIDY=dry (manual runs) only counts. Counts only in the log.

Dec 2026: also reports new emails to enquiries@gamsa.au (filed in the admin inbox by the gamsa-helper Worker), and
prints INBOX_CLEAR when nothing is waiting any more (no pharmacist to approve, nothing held, no feedback still
open), so the workflow closes the inbox issue by itself. Emails are reported once but never hold the issue open
(21 Dec 2026): they already reach the GAMSA Gmail and are answered there, so marking them done here as well was a
second job for nothing.
"""
import hashlib, hmac, json, os, pathlib, re, sys
import requests

STATE = pathlib.Path(__file__).resolve().parents[1] / "data" / "inbox-state.json"
SITE = "https://gamsa.au"
OUT = pathlib.Path("/tmp/inbox.md")
TITLE = pathlib.Path("/tmp/inbox-title.txt")
ACK = pathlib.Path("/tmp/inbox-ack.json")
FAIL_DAYS = 2   # this many failed days in a row open the inbox issue


def tag(ahpra, key):
    """Keyed hash of a registration number for the public state file (cannot be reversed without ADMIN_TOKEN)."""
    return hmac.new(key.encode(), str(ahpra).strip().upper().encode(), hashlib.sha256).hexdigest()[:16]


def diff(feedback, pending, state, key=""):
    """Return (new_feedback, new_pending, new_state)."""
    # feedback rows arrive already filtered to notified=0 by the API, so a reset state file can never re-report them
    last = int(state.get("lastFeedbackId", 0))
    seen = set(state.get("pendingSeen", []))
    new_fb = sorted([f for f in feedback if not f.get("notified")], key=lambda f: int(f["id"]))
    new_pd = [p for p in pending if tag(p["ahpra"], key) not in seen]
    new_state = {"lastFeedbackId": max([last] + [int(f["id"]) for f in feedback]),
                 "pendingSeen": sorted({tag(p["ahpra"], key) for p in pending})}
    return new_fb, new_pd, new_state


def new_sightings(sightings, state):
    """Sightings newer than the last one reported. First run with no record only sets the baseline."""
    ids = [int(x["id"]) for x in sightings]
    if "lastSightingId" not in state: return [], max(ids, default=0)
    last = int(state["lastSightingId"])
    return sorted([x for x in sightings if int(x["id"]) > last], key=lambda x: int(x["id"])), max([last] + ids)


def ids(rows):
    return ", ".join(str(int(r["id"])) for r in rows if str(r.get("id", "")).strip().isdigit())


def new_held(held, state):
    """Pharmacist reports held for a missing or wrong report key, newer than the last ones reported."""
    ids_ = [int(x["id"]) for x in held]
    if "lastHeldId" not in state: return sorted(held, key=lambda x: int(x["id"])), max(ids_, default=0)
    last = int(state["lastHeldId"])
    return sorted([x for x in held if int(x["id"]) > last], key=lambda x: int(x["id"])), max([last] + ids_)


def link(**q):
    """Admin page link carrying ids only (never the token)."""
    return f"{SITE}/admin?" + "&".join(f"{k}={v}" for k, v in q.items())


def body(new_fb, new_pd, new_si=(), new_hd=()):
    """Issue body for the public repository: counts and row ids only, plus admin-page links with ids only.
    Never a message, email, name, AHPRA number, pharmacy, suburb or note (see the module docstring)."""
    out = ["Counts only: the details stay in the site's database. Each link opens the admin page; sign in with your "
           "email address, then follow the steps on screen.\n"]
    safe = [f for f in new_fb if f.get("topic") == "safety"]   # Dec 2026 audit: the form's "safety concern" choice
    if safe:
        out.append(f"- **Safety concern about medicine information: {len(safe)}** (ids {ids(safe)}). Read these first: "
                   f"{link(feedback=ids(safe).replace(', ', ','))}")
    if new_fb:
        out.append(f"- **New feedback: {len(new_fb)}** (ids {ids(new_fb)}). Read or delete: {link(feedback=ids(new_fb).replace(', ', ','))}")
    if new_pd:
        out.append(f"- **Pharmacist registrations waiting: {len(new_pd)}**. Check on the Ahpra register, then approve or block: {link(show='pharmacists')}")
    if new_hd:
        out.append(f"- **Pharmacist reports held (report key missing or wrong): {len(new_hd)}** (ids {ids(new_hd)}). "
                   f"Publish, send a key, or leave: {link(report=int(new_hd[0]['id'])) if len(new_hd) == 1 else link(show='pharmacists')}")
    if new_si:
        waiting = [x for x in new_si if str(x.get("published", 1)) in ("0", "False", "false")]
        out.append(f"- **New patient sightings: {len(new_si)}** (ids {ids(new_si)}), "
                   + (f"{len(waiting)} waiting for you to publish. " if waiting else "already live on the supply page, marked unverified. ")
                   + f"Check or delete: {link(sighting=int(new_si[0]['id'])) if len(new_si) == 1 else link(show='sightings')}")
    # Never put the admin token in the issue: the repository is public.
    return "\n".join(out) + "\n"


def safe(exc):
    """Error text without the query string (it carries the token)."""
    return re.sub(r"\?[^\s'\")]*", "?…", f"{type(exc).__name__}: {exc}")[:300]


def tidy(auth, mode):
    """B-08 (v19.4): 12-month clean-up through /api/admin action "tidy". mode "dry" counts only (manual runs);
    "run" (the monthly run on the 1st) counts first, then deletes. Prints numbers only, never the token or any row."""
    if mode not in ("dry", "run"):
        return
    names = (("feedback", "feedback"), ("sightings", "sightings"), ("reports", "stock reports"), ("csp", "CSP reports"),
             ("pharmacists", "inactive pharmacist registrations"), ("blockedTrimmed", "blocked registrations trimmed to the number"),
             ("mail", "emails"))
    lines = []
    for dry in ((True, False) if mode == "run" else (True,)):
        try:
            r = requests.post(f"{SITE}/api/admin", json={"action": "tidy", "dry": dry}, headers=auth, timeout=60)
            r.raise_for_status()
            j = r.json()
        except Exception as exc:
            print(f"tidy: could not run ({safe(exc)})", file=sys.stderr); lines.append(f"Tidy {'dry run' if dry else 'clean-up'} failed."); break
        c = j.get("counts", {})
        line = (("Tidy dry run" if dry else "Tidy deleted") + f" (older than {j.get('before', '?')}): " +
                ", ".join(f"{label} {int(c.get(k, 0))}" for k, label in names))
        print("tidy: " + line); lines.append(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and lines:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n".join(["### 12-month clean-up"] + [f"- {x}" for x in lines]) + "\n")


def main():
    token = os.environ.get("ADMIN_TOKEN", "").strip()
    if not token:
        print("inbox: ADMIN_TOKEN not set — skipping"); return 0
    auth = {"Authorization": f"Bearer {token}"}
    if "--clear-only" in sys.argv[1:]:
        # Dec 2026: the every-2-hours re-check (recheck.yml) only asks whether anything is still waiting, so the inbox
        # issue closes soon after the last item is dealt with. Reads counts only; changes nothing.
        clear(auth); return 0
    if "--ack" in sys.argv[1:]:   # refresh.yml runs this once the issue really exists, so nothing is marked reported and then lost
        return ack(auth)
    rc = inbox(token, auth)
    tidy(auth, os.environ.get("TIDY", "").strip().lower())   # set by refresh.yml: "run" on the 1st, "dry" on a manual run
    return rc


def failed(state, why):
    """The admin inbox could not be read. A single bad day is only noted (the next run tries again); FAIL_DAYS in a row
    open the issue, once, so new feedback can't pile up unseen."""
    n = int(state.get("failedDays", 0)) + 1
    state["failedDays"] = n
    STATE.write_text(json.dumps(state, indent=1) + "\n")
    print(f"inbox: could not be read, day {n} ({why})", file=sys.stderr)
    if n == FAIL_DAYS:
        OUT.write_text(f"The daily robot has not been able to read the admin inbox for {n} days ({why}). New feedback, pharmacist "
                       f"registrations and sightings are still saved. Until this is fixed, look at {SITE}/admin yourself every day or two.\n")
        TITLE.write_text("The admin inbox can't be read")
        print("INBOX_NEW")
    return 1


def ack(auth):
    """Tell the site which feedback and emails have been reported (ids only)."""
    if not ACK.exists():
        return 0
    rc = 0
    for action, rows in json.loads(ACK.read_text()).items():
        if not rows:
            continue
        try:
            requests.post(f"{SITE}/api/admin", json={"action": action, "ids": rows}, headers=auth, timeout=30).raise_for_status()
        except Exception as exc:
            print(f"inbox: could not mark as reported ({action}: {safe(exc)})", file=sys.stderr); rc = 1
    return rc


def inbox(token, auth):
    out = {}
    ACK.unlink(missing_ok=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    try:
        for key, lst, extra in (("feedback", "feedback", {"new": "1"}), ("pending", "pharmacists", {}), ("sightings", "sightings", {})):
            r = requests.get(f"{SITE}/api/admin", params={"list": lst, **extra}, headers=auth, timeout=30)
            path = f"admin?list={lst}"
            if r.status_code in (401, 403, 404):
                # the site rejected the token: GitHub's ADMIN_TOKEN secret does not match Cloudflare's — fail the step so status.json shows it
                msg = (f"The site rejected GitHub's ADMIN_TOKEN at /api/{path} (HTTP {r.status_code}), so new feedback, pharmacist "
                       "registrations and sightings cannot be read. Make the GitHub secret (Settings → Secrets → Actions → ADMIN_TOKEN) "
                       "exactly match the Cloudflare Pages variable ADMIN_TOKEN, then Run workflow. Close this issue once the next run says nothing new.")
                print(f"inbox: {msg}")
                OUT.write_text(msg + "\n")
                TITLE.write_text("Inbox cannot be read: admin token mismatch")
                print("INBOX_NEW"); return 1   # opens/comments the "inbox" issue, which GitHub emails on
            r.raise_for_status()   # e.g. 429 after too many wrong tokens: report it, do not treat it as "nothing new"
            j = r.json()
            out[key] = j.get(key, [])
            if key == "pending": out["held"] = j.get("held", [])
    except Exception as exc:
        return failed(state, safe(exc))
    fb, pd, si = out["feedback"], out["pending"], out["sightings"]
    new_ml = new_mail(auth)
    new_fb, new_pd, new_state = diff(fb, pd, state, token)
    new_si, new_state["lastSightingId"] = new_sightings(si, state)
    new_hd, new_state["lastHeldId"] = new_held(out.get("held", []), state)
    STATE.write_text(json.dumps(new_state, indent=1) + "\n")
    if not new_fb and not new_pd and not new_si and not new_hd and not new_ml:
        print("inbox: nothing new (token accepted by the admin endpoint for all three lists)")
        clear(auth)   # only on a day with nothing new: anything new keeps the issue open at least until tomorrow
        return 0
    text = body(new_fb, new_pd, new_si, new_hd)
    if new_ml:
        text += (f"- **New emails to enquiries@gamsa.au: {len(new_ml)}** (ids {ids(new_ml)}). They are in your email inbox too. "
                 f"Answer them in Gmail; nothing to mark here (they are also listed at {link(show='mail')}).\n")
    OUT.write_text(text)
    spam = len(new_si) >= 10 or len(new_pd) >= 5 or len(new_fb) >= 15   # far above normal daily volume: possible spam or a bot
    safety = any(f.get("topic") == "safety" for f in new_fb)
    TITLE.write_text(("SAFETY CONCERN — read first: " if safety else "") +
        ("UNUSUAL VOLUME — check for spam: " if spam else "") +
        " / ".join(x for x in [f"New feedback ({len(new_fb)})" if new_fb else "", f"pending pharmacist ({len(new_pd)})" if new_pd else "",
                            f"held pharmacist reports ({len(new_hd)})" if new_hd else "",
                            f"New sightings ({len(new_si)})" if new_si else "", f"New emails ({len(new_ml)})" if new_ml else ""] if x))
    ACK.write_text(json.dumps({"ack": [int(f["id"]) for f in new_fb], "mailack": [int(m["id"]) for m in new_ml]}))
    print("INBOX_NEW"); return 0


def new_mail(auth):
    """Emails to enquiries@ not yet reported (Dec 2026). Empty until the site has the mail list (then the Worker fills it)."""
    try:
        r = requests.get(f"{SITE}/api/admin", params={"list": "mail", "kind": "enquiry", "new": "1"}, headers=auth, timeout=30)
        if r.status_code == 400: return []   # this site version has no mail list yet
        r.raise_for_status()
        return sorted(r.json().get("mail", []), key=lambda m: int(m["id"]))
    except Exception as exc:
        print(f"inbox: could not read emails ({safe(exc)})", file=sys.stderr); return []


WAITING = (("pending", "pharmacist registrations to check"), ("held", "pharmacist reports held"),
           ("sightingsHeld", "sightings waiting to be published"), ("feedbackOpen", "feedback messages not marked done"))
# Emails (mailNew) are left out on purpose: they are handled in Gmail, so they never keep the inbox issue open.


def clear(auth):
    """Print INBOX_CLEAR when nothing in the admin inbox is waiting for Ted, so the open inbox issue can close itself.
    Numbers only. A site without the Dec 2026 count feedbackOpen never reports clear."""
    try:
        r = requests.get(f"{SITE}/api/admin", params={"list": "summary"}, headers=auth, timeout=30)
        r.raise_for_status()
        c = r.json().get("counts", {})
    except Exception as exc:
        print(f"inbox: could not read the summary ({safe(exc)})", file=sys.stderr); return
    if any(k not in c for k, _ in WAITING):
        return
    left = [f"{int(c[k])} {label}" for k, label in WAITING if int(c[k] or 0)]
    if left:
        print("inbox: still waiting: " + ", ".join(left))
    else:
        print("inbox: nothing waiting"); print("INBOX_CLEAR")


if __name__ == "__main__":
    sys.exit(main())
