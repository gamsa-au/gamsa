#!/usr/bin/env python3
"""Renewal reminders (Dec 2026): is anything GAMSA depends on about to run out?

Run weekly by .github/workflows/expiry.yml (Cloudflare's gamsa-helper Worker starts it on time, Monday 09:15 Adelaide).
It reads each date from the source itself where it can, so a renewal is noticed without anyone editing a file:
  - the gamsa.au domain: the .au registry (RDAP) if it ever gives the date; it did not in Dec 2026, so the date kept
    in tools/renewals.json is used. VentraIP auto-renews it with a saved card.
  - the website certificates (gamsa.au, www.gamsa.au): from the live site. Cloudflare renews these by itself about
    30 days ahead, so this only warns when one gets close to running out (14 days).
  - Cloudflare API tokens saved in GitHub (CLOUDFLARE_API_TOKEN for the monthly backup, CLOUDFLARE_ANALYTICS_TOKEN):
    Cloudflare's "verify token" answer.
  - the GitHub token the monthly backup uses to save in the private gamsa-backups project (BACKUP_REPO_TOKEN): GitHub
    gives its end date with every answer.
  - the GitHub token inside the gamsa-helper Worker: passed in by the Worker itself (HELPER_TOKEN_EXPIRES).
  - anything else: tools/renewals.json (name, date, what to do), used when the source cannot be read. An entry
    with "every": "yearly" is a yearly reminder (Dec 2026: the July two-factor check, which used to come from a
    Claude task on Ted's Mac): it is due from warn_days before its date until 30 days after, then moves on a year.
    An entry with "once": true is a one-off date on the site that a person must act on (Dec 2026: a consultation that
    closes, a TGA approval that ends): it is due from warn_days before its date until someone deletes or moves it.
Writes /tmp/expiry.md (the issue text) and a table for the run summary, and prints RENEW_DUE when something is due
within its warning time. The workflow keeps one "renewal" issue open while anything is due and closes it by itself
once every date has moved on (RENEW_OK). A crash prints neither and exits 1. Never prints a token.
"""
import datetime as dt, json, os, pathlib, socket, ssl, sys
import requests

R = pathlib.Path(__file__).resolve().parents[1]
MANUAL = R / "tools" / "renewals.json"
NOW = dt.datetime.now(dt.timezone.utc)
UA = {"User-Agent": "GAMSA-renewal-check (+https://gamsa.au)"}


def parse(s):
    """A date or date-time string in the shapes these sources use, as an aware UTC datetime (or None)."""
    s = str(s or "").strip().replace(" UTC", "+00:00")
    if not s or s.lower() in ("never", "?", "none") or s.startswith("unknown"):
        return None
    for f in (None, "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%d"):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if f is None else dt.datetime.strptime(s, f)
            return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    return None


def domain(name):
    r = requests.get(f"https://rdap.cctld.au/rdap/domain/{name}", headers=UA, timeout=30)
    r.raise_for_status()
    for e in r.json().get("events", []):
        if e.get("eventAction") == "expiration":
            return parse(e.get("eventDate"))
    raise RuntimeError("no expiry date in the registry answer")


def certificate(host):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=20) as sock, ctx.wrap_socket(sock, server_hostname=host) as s:
        return dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(s.getpeercert()["notAfter"]), dt.timezone.utc)


def cloudflare_token(secret):
    """Expiry of a Cloudflare API token, from Cloudflare's own verify answer. None = no expiry set."""
    token = os.environ.get(secret, "").strip()
    if not token:
        raise LookupError("not saved in GitHub")
    h = {**UA, "Authorization": "Bearer " + token}
    urls = ["https://api.cloudflare.com/client/v4/user/tokens/verify"]
    acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    if acct:
        urls.append(f"https://api.cloudflare.com/client/v4/accounts/{acct}/tokens/verify")   # account-owned tokens
    for u in urls:
        try:
            j = requests.get(u, headers=h, timeout=30).json()
        except Exception:
            continue
        if j.get("success") and j.get("result"):
            res = j["result"]
            if res.get("status") != "active":
                raise RuntimeError(f"Cloudflare says this token is {res.get('status')}")
            return parse(res.get("expires_on"))
    raise RuntimeError("Cloudflare did not recognise the token")


def github_token(secret, repo):
    """Expiry of a fine-grained GitHub token, from the header GitHub sends with each answer. None = no expiry set."""
    token = os.environ.get(secret, "").strip()
    if not token:
        raise LookupError("not saved in GitHub")
    r = requests.get(f"https://api.github.com/repos/{repo}", timeout=30,
                     headers={**UA, "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
    if r.status_code != 200:
        raise RuntimeError(f"GitHub answered {r.status_code}")
    return parse(r.headers.get("github-authentication-token-expiration"))


def checks():
    """(name, warn days, how to renew, reader function)."""
    return [
        ("gamsa.au domain", 31, "VentraIP renews it by itself (auto-renew is on and charges the saved card). Check the card "
         "on file at VentraIP is still valid, or renew by hand in VentraIP's account page.", lambda: domain("gamsa.au")),
        ("Website certificate for gamsa.au", 14, "Cloudflare renews this by itself. If it is this close, open Cloudflare > "
         "gamsa.au > SSL/TLS > Edge Certificates and check for an error.", lambda: certificate("gamsa.au")),
        ("Website certificate for www.gamsa.au", 14, "As above: Cloudflare renews it by itself.", lambda: certificate("www.gamsa.au")),
        ("Cloudflare token for the monthly backup (GitHub secret CLOUDFLARE_API_TOKEN)", 31,
         "Make a new token in Cloudflare (My Profile > API Tokens, same permissions) and paste it over the GitHub secret "
         "CLOUDFLARE_API_TOKEN (repo Settings > Secrets and variables > Actions).", lambda: cloudflare_token("CLOUDFLARE_API_TOKEN")),
        ("Cloudflare token for the weekly analytics (GitHub secret CLOUDFLARE_ANALYTICS_TOKEN)", 31,
         "Make a new read-only Account Analytics token in Cloudflare and paste it over the GitHub secret CLOUDFLARE_ANALYTICS_TOKEN.",
         lambda: cloudflare_token("CLOUDFLARE_ANALYTICS_TOKEN")),
        ("GitHub token for the monthly backup's private project (GitHub secret BACKUP_REPO_TOKEN)", 31,
         "Make a new token with this link: https://github.com/settings/personal-access-tokens/new?name=gamsa-backup-upload&description=Lets+the+GAMSA+monthly+backup+save+its+locked+file+in+the+private+gamsa-backups+project&target_name=gamsa-au&expires_in=365&contents=write . Under Repository access pick Only select repositories, then gamsa-backups. "
         "Paste it over the GitHub secret BACKUP_REPO_TOKEN (gamsa repo Settings > Secrets and variables > Actions).",
         lambda: github_token("BACKUP_REPO_TOKEN", "gamsa-au/gamsa-backups")),
        ("GitHub token inside Cloudflare's on-time starter (gamsa-helper Worker, secret GITHUB_TOKEN)", 31,
         "Make a new token with the link in workers/helper/README.md and save it as the Worker's GITHUB_TOKEN secret "
         "(Cloudflare > Workers & Pages > gamsa-helper > Settings > Variables and Secrets).", helper_token),
    ]


def helper_token():
    v = os.environ.get("HELPER_TOKEN_EXPIRES", "").strip()
    if not v or v == "?":
        raise LookupError("only known when Cloudflare starts this check")
    if v == "never":
        return None
    d = parse(v)
    if d is None:
        raise RuntimeError(v[:80])
    return d


def main():
    rows, due, manual = [], [], []
    try:
        manual = json.loads(MANUAL.read_text()) if MANUAL.exists() else []
        if not (isinstance(manual, list) and all(isinstance(m, dict) and m.get("name") for m in manual)):
            raise ValueError("every entry needs a name")
    except ValueError as e:   # a slip while editing by hand: say so, instead of losing every hand-kept reminder
        manual = []
        due.append(("The list of dates, tools/renewals.json", NOW, 0, f"The file can't be read ({str(e)[:120]}), so its reminders are off. On GitHub, open the "
                    "file's History, compare the last change (often a missing comma or quote mark) and fix it."))
        rows.append(("tools/renewals.json", "can't be read", str(e)[:120]))
    for name, warn, how, read in checks():
        when, note = None, ""
        try:
            when = read()
            if when is None:
                rows.append((name, "no end date", "")); continue
        except LookupError as e:          # not set up (yet): just say so
            rows.append((name, "not checked", str(e))); continue
        except Exception as e:            # could not read: fall back to the hand-kept date, if there is one
            note = f"could not read it ({type(e).__name__}: {str(e)[:120]})"
            m = next((x for x in manual if x.get("name") == name), None)
            when = parse(m.get("expires")) if m else None
            if when is None:
                rows.append((name, "unknown", note)); continue
            note += "; using the date in tools/renewals.json"
            how += (" Once it is renewed, change its date in tools/renewals.json (on GitHub: open the file, press the pencil, "
                    "edit, Commit changes) so this reminder moves on.")
        days = (when - NOW).days
        rows.append((name, when.strftime("%d %b %Y"), f"{days} days left" + (f" ({note})" if note else "")))
        if days <= warn:
            due.append((name, when, days, how))
    for m in manual:   # hand-kept items that no reader above covers
        if any(m.get("name") == c[0] for c in checks()):
            continue
        when = parse(m.get("expires"))
        if not when:
            rows.append((m["name"], "no date", "its date in tools/renewals.json can't be read"))
            due.append((m["name"], NOW, 0, "Its date in tools/renewals.json can't be read. Write it as year-month-day, for example 2027-07-01."))
            continue
        if m.get("every") == "yearly":   # a yearly check, not an expiry: due from warn_days before until 30 days
            while (when - NOW).days < -30:   # after, then it moves itself on a year (nobody edits the file)
                when = when.replace(year=when.year + 1, day=min(when.day, 28) if when.month == 2 else when.day)
        days = (when - NOW).days
        rows.append((m["name"], when.strftime("%d %b %Y"), f"{days} days left (from tools/renewals.json)"))
        if days <= int(m.get("warn_days", 31)):
            how = m.get("how", "")
            if m.get("once"):
                how += (" When it is done, delete this entry from tools/renewals.json (on GitHub: open the file, press the pencil, "
                        "edit, Commit changes) and this reminder stops.")
            due.append((m["name"], when, days, how))

    table = ["| What | Date | Note |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows]
    print("\n".join(table))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Renewal dates\n\n" + "\n".join(table) + "\n")
    if due:
        lines = ["Something GAMSA depends on runs out soon, or a date on the site needs a person. Do what each line says, and this issue closes itself at the next weekly check.", ""]
        for name, when, days, how in sorted(due, key=lambda x: x[1]):
            if any(m.get("name") == name and (m.get("every") == "yearly" or m.get("once")) for m in manual):
                lines.append(f"- **{name}**: due {when.strftime('%d %b %Y')}. {how}")
            else:
                lines.append(f"- **{name}**: runs out {when.strftime('%d %b %Y')} ({'already ran out' if days < 0 else f'{days} days'}). {how}")
        lines += ["", "All dates:", "", *table]
        pathlib.Path("/tmp/expiry.md").write_text("\n".join(lines) + "\n")
        print("RENEW_DUE")
    else:
        print("RENEW_OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("renewal check failed:", type(e).__name__, str(e)[:200])
        sys.exit(1)
