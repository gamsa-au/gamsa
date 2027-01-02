# GAMSA handover guide

Last updated 2 Jan 2027 · Ted South

*This file is the GAMSA handover guide. It is also shown, behind the admin email login, at gamsa.au/admin/guide. To change it, edit this file on GitHub (pencil button): the admin page updates a few minutes later. It is public, like the rest of this repository, so it never holds passwords, keys or private addresses, and its list of accounts is kept behind the admin login only.*

## Start here

GAMSA mostly runs itself. Without AI, a successor needs about an hour a week for routine checks, plus extra time whenever page wording changes. **\[check: this time estimate is a guess\]**

**What gamsa.au is.** A free information site about gender-affirming medicines in South Australia: supply and shortages, PBS costs, doses, how to use each form, an Easy Read version, and downloads for clinics. Ted South, a registered pharmacist, writes and checks it. There are no cookies, ads or log-ins.

**How it works, in five parts.**

1. **The files** live on GitHub, in the repository `gamsa-au/gamsa` (organisation gamsa-au, owned by the GitHub login gamsa-admin). Page wording is in the `content` folder, the look is in `src/css`, the page layouts are in `sitegen`, and `build.py` turns them into the website.
2. **Cloudflare Pages** watches that repository. Every change saved to it is built and live on gamsa.au within a few minutes. There is no separate "publish" button.
3. **Robots on GitHub** (called Actions) run on a timetable: a daily shortage refresh, uptime checks, monthly PBS and link checks, a weekly digest and a monthly backup. When something needs a person, they open a GitHub "issue", and GitHub emails it to updates@gamsa.au, which lands in the GAMSA Gmail and on the Emails screen at gamsa.au/admin.
4. **Three forms** (feedback, pharmacist stock reports, patient sightings) save entries in a Cloudflare database. You review them at gamsa.au/admin, after signing in with an emailed one-time code. The hub (to-do lists, checks and notes) is at gamsa.au/admin/hub, and this guide is at gamsa.au/admin/guide.
5. **Site-down alerts** come as a "down" issue: a robot checks the site every 15 minutes and GitHub emails the issue like any other. (UptimeRobot, an outside service, was dropped in Dec 2026 to save an account.)

![How GAMSA fits together: you change files on GitHub, Cloudflare builds and publishes gamsa.au within about 5 minutes, robots on GitHub check the site and data every day and email you GitHub issues, form entries go into the database and are reviewed at gamsa.au/admin, and the hub at gamsa.au/admin/hub shows what needs doing.](handover-pictures/1-how-it-fits.svg)
**Words used in this guide.** *Repo* means the GitHub repository. *Issue* means a GitHub note that the robots open and GitHub emails to you. *Release* means a batch of changed files saved to the repo. **\[check\]** marks a guess that Ted should confirm.

**The site was rebuilt in December 2026.** The new design (version 22.0) went live on 27 Dec 2026 and Ted approved it. To see the old one, open version 21.5.22 in the repo's history (commit `3e6e588`). If the new design ever had to come off in a hurry, use the rollback in job 5, step 3: the last version of the old design is the deployment before "v22.0".

**Other papers.** *GAMSA start here* (22 Dec 2026, a one-page PDF in the GAMSA folder in the GAMSA Google Drive) is a short map of the vault, this guide, the hub and the accounts. It replaced the older handover pack of 23 Oct 2026. This guide covers everything else, including how to hand GAMSA over (under "Handing it over").

**Passwords.** They are never in this file. Where they are kept, and how a new keeper gets in, is under "Accounts and access to hand over" in the copy of this guide at gamsa.au/admin/guide, behind the admin sign-in. Never put a password in a file, doc or chat.

## Every recurring job

There are 19 recurring jobs (numbers 10 and 11 were retired and are not used). Most start with an email from GitHub, so the main habit is reading those emails and the Monday digest (sent only in weeks with something to look at). Steps for each are in the next section.

![Your GAMSA calendar. Every day, the data refresh, site rebuild and uptime checks run by themselves; a person glances at GitHub alert emails and answers GAMSA email. Every week, the Monday digest and visitor totals run by themselves; a person reads the digest, deals with open issues and reads clinical and policy news. Every month, PBS prices, outside links, the backup and the Safari and Firefox check run by themselves; a person reads the monthly emails, downloads the backup and accepts robot updates. Every year, a person glances at the new PBS figures in January, checks two-factor sign-in in July, renews gamsa.au by about 25 September, and reviews every page against its sources. Whenever it comes up: form entries, page changes, site-down emails, and a failed check that does not fix itself in a day.](handover-pictures/2-calendar.svg)
Nothing in GAMSA runs on AI (since 21 Dec 2026). Ted does each job, and asks Claude for help when he wants it, for example to draft wording, replies or a release.

| # | Job | What starts it | How often | Done now by |
| --- | --- | --- | --- | --- |
| 1 | Read alert emails | A GitHub issue email | A few a month | Ted. Most close themselves |
| 2 | Read the weekly digest | "Weekly digest" issue, Monday about 9 am Adelaide (none in a quiet week) | Weekly | Robot writes it; Ted reads it |
| 3 | Answer form entries (feedback, pharmacists, sightings) | "inbox" issue from the daily check | When they come (about 1 or 2 a month so far) | Ted |
| 4 | Answer GAMSA email | New mail to the GAMSA mailbox | Look daily | Ted |
| 5 | Site is down | "down" issue | Rare (once, Oct 2026) | Robots spot it; Ted acts |
| 6 | Shortage data stopped updating, or a shortage could not be matched | "scraper" or "supply" issue | A few times a year, usually the TGA site being down | Usually fixes itself; otherwise Ted |
| 7 | A page broke after a change | "live" or "browsers" issue | Rare, after a change | Ted |
| 8 | PBS prices or listings changed | "pbs" issue, after the 1st | Most months | Ted |
| 9 | Outside links broken | "links" issue, after the 1st | Most months | Ted |
| 12 | Clinical and policy news | "CLINICAL UPDATE" issue from the weekly robot | When something new turns up | Ted |
| 13 | Change page wording (a release) | Ted, a reader, or jobs 6 to 12 | As needed, often weekly lately | Ted |
| 14 | Accept robot updates | One grouped pull request from Dependabot | At most monthly | Ted merges |
| 15 | Keep a backup | "Monthly backup" run on the 2nd | Monthly | Robot (site files and the encrypted database) |
| 16 | New PBS figures | Your calendar, about 2 January | Yearly | Robot updates the website; a person glances at the Costs page |
| 17 | Two-factor check | July | Yearly | Ted (hub item D-04) |
| 18 | Renew gamsa.au | About 25 Sep 2027 (auto-renew is on) | Yearly | Ted |
| 19 | Clinical review of every page | Review dates on each page (last 28 Dec 2026) | Yearly **\[check cycle\]** | Ted |
| 20 | Keep the hub up to date | Any of the above | Weekly | Ted. Its checks and release notes update by themselves |
| 21 | Check cited sources still say what the pages say | "refreview" issue, about the 5th of January, April, July and October | Every 3 months (from January 2027) | Robot lists what changed; a person reads and ticks |

**Dates coming up.**

- 2 Jan 2027: new PBS figures (job 16).
- About 5 Jan 2027: the first quarterly reference review (job 21). It lists every source, so it is the longest one.
- 19 Jan 2027: the NHMRC consultation has closed. Take the "comment closes" words off the Parents page and the Easy Read parents guide. A "renewal" issue reminds you.
- 28 Feb 2027: the patch swap approval ends. Check whether the TGA extended it. A "renewal" issue reminds you from the end of January and lists the pages.
- 30 Jun 2027: Estradot is due back (the TGA's date on 22 Dec 2026). The Supply page follows the TGA's date by itself.
- When a First Nations reviewer replies: the Aboriginal and Torres Strait Islander page is built but held. It was made before the December redesign, so it may need small changes to fit. It goes live only after Ted approves.
- 1 Jul 2027: job 17. About 25 Sep 2027: job 18.
- 1 Jan 2028, then every January: the new world list of drugs banned in sport starts. Check the sport page and its Easy Read guide against it. A "renewal" issue reminds you.

### Jobs that do themselves

- **On-time checks.** A Cloudflare Worker called "gamsa-helper" starts the scheduled GitHub checks on time, every 15 minutes (running since 12 Dec 2026). GitHub's own timers stay as a back-up, and a late copy stops itself. If the Worker stops, an "ontime" issue opens. Its GitHub key is kept only in Cloudflare, as the Worker secret GITHUB\_TOKEN, and runs out about 14 Dec 2027. A "renewal" issue warns a month before. Instructions are in workers/helper/README.md in the repo.
- **GAMSA email.** Mail to updates@, enquiries@ and info@gamsa.au goes to the Worker, which forwards it to the GAMSA Gmail and files a copy in the Emails screen at gamsa.au/admin, with a Mark done button. Use updates@gamsa.au for news alert sign-ups (job 12). To undo, change the rule in Cloudflare Email Routing back to "Send to an email" with the GAMSA Gmail. Feedback gets Mark done too.
- **Issues that close themselves.** Most issues close within hours of the problem clearing. A robot re-checks after each 15-minute uptime check: live every 2 hours, browsers every 6 hours, backup, renewal, links, watchfail and watchhand daily, and the data refresh as soon as the TGA answers. Inbox, preview and digest issues close once nothing is left. Only "pbs", "watch" and "refreview" issues need a person to close them.
- **Renewal reminders.** A weekly job opens a "renewal" issue a month before gamsa.au, the Cloudflare backup token, the GitHub key that saves the backup or the Worker's GitHub key runs out, and 14 days before a website certificate ends. The gamsa.au date is kept by hand in tools/renewals.json: update it after each renewal (job 18). The same file holds one-off dates that a page depends on, such as the end of the patch swap approval. Add one when a page gains a date that will pass.
- **Previews.** Push a change to a branch whose name starts with preview- and a "Preview ready" issue gives private test links. It closes when the change reaches main.
- **Automatic undo (22 Dec 2026).** After each release the live check looks at every page. If pages don't load or don't draw, it looks again 2 minutes later, and if they are still broken it puts every file (except the robots' own settings in .github) back as it was at the last release that passed, with one "Undo release" commit. Cloudflare publishes that in about 5 minutes and another live check confirms it. It never undoes an undo, a re-check or a check started by hand, and does nothing when the whole site is down (that is Cloudflare, not a release). Each checked commit gets a "Live check" tick or cross on GitHub; the undo goes back to the newest commit with a tick.
- **Release notes in the hub (2 Jan 2027).** Once the live check passes, a robot writes what was released into the hub's History: the version, the date, what changed (from content/changes.json, or the pull request's title when the pages did not change) and the pull request number. It also notes a release that was undone. So give each pull request a plain title, and add a line at the top of content/changes.json when a page changes. A change to the robots only is noted after the next daily data refresh. It never touches the to-do list or the plan. If notes stop, open GitHub, Actions, Live check after release, and read "Write the release in the hub" in the last run.
- **Saved copies for visitors (22 Dec 2026).** Each visitor's browser keeps a copy of the last 30 pages they opened. If gamsa.au can't be reached, a page they opened before is shown from that copy with a dated "Saved copy" strip; any other page shows a short "can't be reached right now" page with emergency and pharmacist advice. Discreet browsing and Quick exit clear the copies. `"savedCopy": false` in site-config.json switches this off (see "Site notices and the offline switch").
- **Cloudflare watchdog (21 Dec 2026).** Every 15 minutes the gamsa-helper Worker also checks three things on its own, without GitHub: that gamsa.au loads (an email after two failed checks in a row), that GitHub's 15-minute site check has run in the last 2 hours (also after two failed checks in a row), and that the daily data refresh has finished in the last 36 hours. It sends one "Needs a look: ..." email when something goes wrong and one "Fixed: ..." email when it comes right, to the GAMSA Gmail. So if GitHub itself stops, someone still hears about it.
- **Visits and downloads (27 Dec 2026).** gamsa.au/admin/traffic shows visits, page views and downloads day by day, which files were downloaded on which days, the pages people read and where they came from. Since 29 Dec 2026 robots are left out: a download is someone pressing the file's link on gamsa.au, files opened from Google, an email or a QR code are counted separately as "opened directly", and requests from hosting companies are skipped (the list is in functions/_lib/robots.js and rarely needs a change). It updates itself: the site counts downloads as they happen, and the "Visitor numbers" robot saves Cloudflare's visit figures every 3 hours. If the visit bars stop, open GitHub, Actions, Visitor numbers and read the last run. gamsa.au/api/pulse gives the same daily totals, without pages or places, to a phone widget; anyone with that address can read it.
- **Page speed (21 Dec 2026).** The Monday visitor robot (Weekly analytics) also reads how fast pages loaded for real visitors. A slow week opens a "speed" issue, which closes itself after a week that is fine again. The hub's Checks page shows the figures.

## How GAMSA spots clinical updates

Robots on GitHub check for news that could make a page out of date. They never change clinical wording themselves. Each one opens a GitHub issue, which GitHub emails to you, and a person decides what to do.

| When | What the robot checks | What you get |
| --- | --- | --- |
| Every day | TGA medicine shortage data for the Supply page, and that this data still matches the medicine pages | A "scraper" issue, only if it fails. A "supply" issue if a TGA shortage notice stopped matching a product on the site (the shortage stays on the site for up to a week so a person can look) |
| Every day (about 5:30 am Adelaide) | Government alert emails sent to updates@gamsa.au (TGA safety information and health professional updates, PBS news, NHMRC and Health Department updates): any that name a GAMSA medicine or care topic | A **"CLINICAL UPDATE: TGA email – check Finasteride page"** style issue (it names the source and the topic), which GitHub emails, listing the GAMSA pages it may affect. Nothing if nothing is relevant |
| Every Sunday (the email comes Monday morning) | Guideline, regulator and news sources, looking for new items that mention a GAMSA medicine or gender care: NHMRC guidelines and puberty suppressant advice, AusPATH standards of care, TGA safety alerts, TGA news, PBS news, Health Department news, Queensland Government statements, the RCH gender service, UK HRA news (PATHWAYS trial), TGA's RSS feeds, and government alert emails sent to updates@gamsa.au | A **"CLINICAL UPDATE: ..."** issue (label "watch") listing each new item with its link and the GAMSA pages it may affect |
| 1st of each month | PBS prices and Safety Net figures (the site updates these by itself), brand premiums and listings, and broken outside links | "pbs" and "links" issues, when something changed |
| Every Monday | Nothing new: it rolls up the week | The Monday digest email, listing every open issue and failed check |
| About the 5th of January, April, July and October | Every source cited on gamsa.au (about 275): whether its text, or the gamsa.au sentences that cite it, changed since a person last checked it, and whether its link still works | A **"Needs a look: Reference review"** issue (label "refreview") with a tick box for each source to check, and a review sheet. Job 21 |

**Sites that block robots.** NHMRC, the TGA and the Health Department block GitHub's servers (and Cloudflare's): their firewall sends back an "Access Denied" page whatever the robot calls itself. The block is deliberate, so the robot does not try to get round it. It keeps to the two ways these sites leave open:

- Their RSS feeds and pages, read through a fresh copy saved by the Internet Archive (a public library of web pages). The robot checks that the copy is the real page, not a block page or an empty feed, and that it is under 8 days old. A test on 14 Dec 2026 read all 11 sources: 5 directly and 6 through the archive.
- Their email alerts, sent to updates@gamsa.au (job 12). The robot reads these too, but only from government senders that pass the sender check.

Every run of "Refresh site data" on GitHub (Actions, open a run, Summary) lists each source and how it was read, so you can see at a glance whether the archive route is being used.

**If a source can't be read.** A "watchfail" issue opens that week and the daily run keeps trying; it closes itself when the source reads again. If a source stays unreadable for 21 days, a "watchhand" issue asks a person to open that source's link and look for anything new about hormones, puberty blockers, shortages or gender care, then write "checked" in a comment. It repeats about once a month while the source stays unreadable, and closes itself when the robot can read every source again. If the check itself breaks, a "watchfail" issue says it stopped with an error (that needs a developer: see "Skills a successor needs"). If the Sunday run is missed, the next daily run does the full check.

**How to tell a real clinical update from the rest (since 19 Dec 2026).** Only an issue whose title starts **CLINICAL UPDATE:** needs clinical reading. It means an item names a GAMSA medicine (for example finasteride, testosterone, oestradiol) or a care topic (puberty blockers, the NHMRC guidelines, AusPATH), and the issue says which gamsa.au pages it may affect. Items that only matched a general word such as "shortage" or "hormone" are routine: they never open an issue, and are listed at the bottom of a clinical issue or on the run's Summary page. The weekly TGA shortage report is routine too, because the Supply page already follows the TGA's shortage database every day. The government's own emails are filed as read in the GAMSA/News label, so the CLINICAL UPDATE issue email is the one to watch for. To change what counts as clinical, or which pages a topic points to, edit `scraper/watch_topics.py` (job 13 has the steps for editing a file on GitHub).

**Who reads the flags after handover:** someone with clinical knowledge, ideally a registered pharmacist, because a flag can mean a change to a dose, a warning or who can get a medicine.

1. Open the issue from the email and read each item it lists, following its link.
2. Decide whether any GAMSA page now says something out of date or wrong. Most weeks the answer is no.
3. If a page needs changing, update it (job 13), with a source for every clinical fact.
4. Close the issue with a one-line comment: what you changed, or "Read, nothing to change".

## How to do each job by hand

Each job below needs only a web browser and the accounts under "Accounts and access to hand over". None of it needs Claude. Rough times are guesses.

### Jobs 1 and 2: alert emails and the Monday digest (10 minutes a week)

![What to do when GitHub emails you. Each label in the email title has a card showing how urgent it is (do it now, this week, this month, or just read it) and which job in this guide covers it: down, live, inbox, scraper, supply, browsers, backup, renewal, pbs, links, watchfail, ontime, digest, Dependabot and Preview ready.](handover-pictures/3-when-github-emails.svg)
1. GitHub emails each new issue to updates@gamsa.au. The label in the title says what it is: `scraper`, `down`, `live`, `browsers`, `inbox`, `supply`, `pbs`, `links`, `backup`, `digest`, and every 3 months `refreview` (job 21).
2. On Mondays a "Weekly digest" issue comes only when a problem is still unresolved: a failed check that has not recovered, or an open issue other than a "Preview ready" note or the quarterly reference review (which stays open for weeks by design, so it is only listed when a digest goes out anyway). It lists those, and shows the week's already-recovered failures separately. No Monday email means nothing to do.
3. For each open issue, follow the matching job below.
4. Most issues close themselves once the check passes again. Close the others by hand (Close issue button) once dealt with. Less common ones: "watchfail" (a news source could not be read; it usually clears itself the next week), "watchhand" (a source has been unreadable for 21 days, so a person must look at it by hand: see the section on clinical updates), "renewal" (something runs out within a month: renew it, then update tools/renewals.json), "ontime" (the gamsa-helper Worker has stopped; GitHub's own timers carry on, so it is not urgent) and "Preview ready" (test links for a preview branch: just read it).

### Job 3: form entries (10 minutes each time)

1. The daily check opens an "inbox" issue when there is new feedback, a pharmacist waiting, a held report or a new sighting. It shows counts only, never names.
2. Open [gamsa.au/admin](https://gamsa.au/admin), sign in with an emailed one-time code (it stays signed in for 24 hours), and press the list you need.
3. **New pharmacist:** press Open, then Open the Ahpra register. Check the registration number and name match. Press Approve (or Block). Then press Email the key, check the address and press Send.
4. **Report or sighting held:** publish it if it looks genuine; otherwise delete it. A public sighting is held when it has a note, a medicine name the site does not know, or an odd pharmacy or suburb name.
5. **Spam sighting or message:** press Open, then Delete.
6. **Real feedback:** reply from the GAMSA mailbox if they left an email. If it points to a wrong fact, fix the page (job 13).
7. The "inbox" issue closes itself the next day once nothing is waiting. Emails are listed in it too, but they never keep it open: answer them in Gmail (job 4).

### Job 4: GAMSA email (10 to 30 minutes a week)

1. Open the GAMSA Gmail, or the Emails screen at gamsa.au/admin. Mail sent to enquiries@ and info@gamsa.au lands in both. **(Checked 12 Dec 2026: Cloudflare Email Routing sends enquiries@gamsa.au to the gamsa-helper Worker, which forwards it to the GAMSA Gmail and files a copy in the Emails screen. The GAMSA Gmail forwards a copy to Ted's own Gmail. Ted replies from his own Gmail, using "Send mail as enquiries@gamsa.au". At handover that forward is turned off or changed: see "Handing it over".)**
2. Filters in Ted's own Gmail (set up 13 Dec 2026) give all GAMSA mail the "GAMSA" label. Routine mail skips the inbox and is marked read: GAMSA/GitHub (self-closing issues and pull request notices), GAMSA/News (TGA, PBS, Health Update and NHMRC alerts to updates@) and GAMSA/Automatic (DMARC reports, auto-replies, confirmations, VentraIP and Cloudflare marketing). Mail from real people, issues that need a person, and security, payment or expiry mail stay in the inbox. The filter for GitHub mail must let any email whose subject has "CLINICAL UPDATE" (added 19 Dec 2026) or "Needs a look" (added 21 Dec 2026) through to the inbox, so those are never filed as read. Since 21 Dec 2026 every issue that needs a person starts with "Needs a look:", and so do the Cloudflare watchdog's emails (job 5). The filters match the GAMSA addresses, so the next maintainer can copy them into their own Gmail.
3. Reply from the GAMSA address with the GAMSA signature.
4. Never give personal medical advice by email. Point people to their prescriber or pharmacist.

**How replies from enquiries@gamsa.au are sent (Resend).** Cloudflare can only receive GAMSA mail, not send it. Replies "from enquiries@gamsa.au" go out through Resend (resend.com), a sending service, set up 8 Dec 2026. Gmail's "Send mail as" setting for enquiries@gamsa.au holds a Resend key, so Gmail hands each reply to Resend, which sends it signed as gamsa.au. Resend has no password of its own: it signs in with Google, using the GAMSA Gmail (checked 21 Dec 2026: Resend is listed under the GAMSA Google account's linked apps). Resend keys do not expire.

- Keep the three Cloudflare DNS records named send, rsend and resend.\_domainkey (each has a comment saying so). Deleting them makes replies fail or land in spam, because gamsa.au now tells other mail servers to set aside mail that fails its checks (DMARC "quarantine", since 21 Dec 2026; to undo, edit the \_dmarc record back to p=none).
- If Resend stops: replies bounce back to you with an error. Reply from the GAMSA Gmail itself until it is fixed.
- At handover: the new person signs in to Resend, makes a new key (API Keys, Create API key, Sending access, domain gamsa.au), puts it in their own Gmail's "Send mail as" (server smtp.resend.com, port 465, user name resend, password = the new key), then deletes the old key.

### Job 5: site is down (15 minutes)

You hear about it from a "down" issue, which GitHub emails to updates@gamsa.au. The robot checks the site every 15 minutes, and the issue closes itself once the site is back. A second watcher in Cloudflare (below) also emails "Needs a look: gamsa.au is down" if GitHub is the thing that has stopped.

1. Open gamsa.au on your phone using mobile data. If it loads, it was a short blip.
2. Look at [cloudflarestatus.com](https://www.cloudflarestatus.com) for a Cloudflare outage. If there is one, wait.
3. If it broke straight after a change: Cloudflare, Workers & Pages, gamsa, Deployments. Find the last good one and press its three-dot menu and choose Rollback to this deployment. Then fix the file on GitHub the same day, because the next daily refresh publishes again.
4. Check the domain has not expired (VentraIP).
5. The "down" issue closes itself when the site is back.

### Job 6: shortage data stopped updating, or a shortage could not be matched (5 minutes, unless it lasts)

1. Open the "scraper" issue and its link to the failed run.
2. The usual cause is the TGA website being down. Wait: a robot re-runs the refresh as soon as the TGA answers again, and the issue closes by itself.
3. To try now: GitHub, Actions, Refresh site data, Run workflow, Run workflow.
4. If it fails three days running, the TGA site may have changed. That needs a developer. Meanwhile the site keeps the last good data, shows the date it was last checked and, once the data is over 2 days old, an amber notice strip on every page (see "Site notices and the offline switch").

**A "supply" issue** means the TGA page answered, but one or more products that had a shortage notice yesterday could not be found on it today. That can be a renamed product, a change to the TGA page, or a shortage that ended. For up to 7 days the site keeps showing the shortage instead of "no problem". Search the product on the TGA page linked in the issue. If it was renamed there, add its new name in `data/manual.json` (the issue says how). If the shortage really ended, there is nothing to do: the issue closes itself.

**It has happened before:** from 10 to 13 Dec 2026 the TGA's shortage database refused all connections. The site kept its last good data, showed a notice strip, and put itself right when the TGA answered. Nothing needed doing.

**The TGA's address changed, Dec 2026:** the shortage database is now read, and linked, at `apps.tga.gov.au/shortages/search`. The Health Department shut the older address (`/prod/msi/search`) over the 2026 holidays. The links on the pages, `scraper/refresh.py` and the "is the TGA back" check in `.github/workflows/recheck.yml` all use the new one.

### Job 7: a page broke after a change

1. Open the "live" or "browsers" issue. It names the page and the problem.
2. If pages stopped loading after a release, the live check has usually undone it already: the issue starts with **Automatic undo** and main has a new "Undo release" commit. The undone change is still in the history; fix it and release it again. If the issue says the undo did not happen or did not fix it, or readers still cannot use the page, roll back in Cloudflare (job 5, step 3).
3. If it is a wording or link mistake, fix the file (job 13). Anything else needs a developer.
4. If something only looks wrong on one phone, tablet or browser, tell the developer the page, the device and the browser. They can repeat it with `python3 tools/browser_checks.py` (its first lines list every part). Since 28 Dec 2026 the full check looks at every page at nine widths, 320 to 2560 pixels, for words that overlap, are cut off or break in the middle, tests the top bar at every width from 280 to 1499 pixels, and works the menu, search, tables and tools by touch on nine phones and tablets. The "Safari and Firefox check" compares 38 pages at eight sizes with Chrome, after every change to the site and once a month.
5. The issue closes itself when the next check passes.

### Jobs 8 and 9: the monthly issues (1 to 2 hours a month)

1. **"pbs" issue:** it names the PBS items whose prices or listings changed. The dollar figures on the site update by themselves. Read the Costs page and the named medicine pages for any sentence that no longer fits, and fix it (job 13).
2. **"links" issue:** it lists each broken outside link and the page it is on. Find the new address on the other organisation's site, then change it in the content file (job 13). If the document is gone, remove the link. Until it is fixed, the page shows a small "This link isn't working right now" note beside that link. The links are re-checked every day, and the note and the issue clear by themselves once the link works.
3. Revised product information and consumer leaflets are part of the quarterly reference review (job 21). For a revised one, read its "Summary table of changes" at the end. If a warning or dose changed, update the medicine page and its reference date (job 13). This needs a pharmacist.
4. TGA safety alerts reach the weekly robot by email (job 12), so they need no separate monthly look. Google Search Console (Performance, last 28 days) is optional: open it when you want to know how people find the site.

### Job 12: clinical and policy news (15 minutes a week)

Whenever a "CLINICAL UPDATE:" issue email arrives (about 5:30 am Adelaide, on the day after a government alert or Sunday check finds something), follow the four steps under "Who reads the flags after handover" in the section How GAMSA spots clinical updates, above. Email alerts are a second net. They go to updates@gamsa.au, so the robot reads them too:

- Email alerts are set up, all to updates@gamsa.au (confirmed 12 and 13 Dec 2026): TGA's Safety Information, Health professional update and Scheduling update (tga.gov.au/subscribe-updates), NHMRC's Tracker newsletter (nhmrc.gov.au/signup), PBS News (pbs.gov.au/subscribe) and the Health Department's Health Update (health.gov.au, Subscribe to Health Update). To change or stop one, use the manage preferences or unsubscribe link at the bottom of any of its emails. At handover nothing needs moving, because they go to a GAMSA address.
- If a "watchhand" issue is open, a source can't be read by the robot (usually NHMRC, the TGA or the Health Department blocking it). Open each link in the issue, look for new items about GAMSA medicines or gender care, handle any as above, then write "checked" in a comment. It is about 10 minutes a month.
- Every few months, read the AusPATH standards of care page in full. The robot watches it too, but a new version needs a person to read it.
- When an alert touches a GAMSA medicine, read it and decide whether a page needs changing (job 13).

### Job 13: updating a page by hand (15 minutes for a small fix)

Each page's words are in the `content` folder on GitHub, in a file whose first line is the page's title. For example "Costs and the PBS" is `content/costs.json` and "Doses and formulations" is `content/dosing.json`. Medicine pages are all in `content/medicines.json`, and Easy Read guides are in `content/easyread.json`. Notes on the Supply page are in `data/manual.json`. Sentences that appear on several pages (for example when to call 000) are written once, in `content/shared.json`; a page shows one with `{{S:its-name}}`, so a change there changes every page.

There is no date to change inside a page's own file (the About page, with its "updated" line, is the only exception). The date readers see comes from content/changes.json ("Last updated") or content/review-dates.json ("Last reviewed"): steps 5 and 6 below. Cloudflare rebuilds the site a few minutes after each change, and if the build fails, the live site stays as it was.

![Change words on a page, on the GitHub website, in five steps: 1, find the file by searching the repo for a sentence from the page. 2, open the file and press the pencil (Edit this file). 3, change only the words inside the quote marks, keeping every quote and comma. 4, press Commit changes, write what changed, press it again. 5, wait 5 minutes, look at the page, and check the Live check is green. Then, every time, add one line to content/changes.json. If the page did not change after 10 minutes, the build failed: open the file's History and fix the missing quote or comma.](handover-pictures/4-change-a-page.svg)
**A small fix, straight on the GitHub website:**

1. On GitHub, search the repo for a sentence from the page to find the right file and line.
2. Open the file and press the pencil (Edit this file).
3. Change only the words between the quote marks. Leave every quote mark, comma and bracket as it is. To put a quote mark inside the words, type `\"`.
4. Press Commit changes, write a short note of what changed, keep "Commit directly to the main branch", and press Commit changes.
5. Open `content/changes.json` the same way. Copy the whole top entry line, including the comma at its end, paste it above itself, and change its date, version, pages and text. This is what readers see on gamsa.au/changes and in each page's "Last updated" date.
6. If you checked the whole page against its sources, change its date in `content/review-dates.json`.
7. Wait about 5 minutes, then open the page on gamsa.au and check it. In GitHub Actions, "Live check after release" should turn green.
8. If the page did not change, the build failed, usually because of a missing comma or quote. The old site stays live. Open the file's History on GitHub, compare it with the version before, and fix the mistake.
9. If an Easy Read guide covers that page, read the guide too and update it if needed.

**A bigger change, tried first:** when you press Commit changes, choose "Create a new branch" instead. Cloudflare builds a private preview copy of the site at its own address (shown in Cloudflare, Workers & Pages, gamsa, Deployments). Check it there, then open the pull request on GitHub and press Merge. **(Branch previews are on: Cloudflare built one for a branch on 12 Dec 2026.)**

**Never edit these files:** `data/medicines.json`, `premiums.json`, `inbox-state.json`, `status.json`, `analytics.json`, `watch-state.json` and `refs-state.json`, or the review sheet in `docs/reference-review`. The robots own them and will overwrite your change. Corrections to supply data go in `data/manual.json`.

**A new page that is not ready for readers** has `"draft": true` in its file. It shows on test copies, with a Draft label, and the build refuses to publish it on the live site until that line is taken out. (The six new pages and three Easy Read guides of the December 2026 redesign were drafts until Ted had read them, on 27 Dec 2026.)

**Clinical wording rules** (Ted's): use Australian sources first, cite a source for every clinical fact, and remove anything without a reputable source.

### Site notices and the offline switch

Four settings in `site-config.json` change what every page shows. Change them on GitHub like any file (job 13); the site updates in about 5 minutes.

- `"notice"`: type a sentence between the quote marks to show it in an amber strip on every page (for example a holiday message). Empty quotes remove it.
- `"autoNotice"`: `true` (the default) shows a strip by itself when the TGA supply data is over 2 days old, naming the TGA database when it can't be reached. It clears at the next good refresh. `false` turns this off.
- `"savedCopy"` (add it only to switch the saved copies off): `false` removes them from visitors' browsers at their next visit. Leave it out, or `true`, to keep them.
- `"offline"`: `true` replaces every page with a GAMSA maintenance page, while forms, the admin pages and the robots keep working. Set it back to `false` to bring the site back. This is the switch to use when the site must be taken offline in an emergency.

### Job 14: robot updates (2 minutes)

1. Once a month Dependabot checks the GitHub tools the robots use and puts every update it finds into one pull request (none in a month with nothing new). It changes only the robots, not the site. Since 21 Dec 2026 it does the same for the Python helpers the robots install (requirements.txt for the website, requirements-robots.txt for the robots and tests) and for the gamsa-helper Worker's packages (workers/helper/package-lock.json, which also gives the backup its copy of wrangler). Those are held at known-good versions, so nothing changes until a pull request is merged. That makes up to three pull requests a month.
2. Open it, wait for the checks to show green ticks, press Merge pull request, then Confirm merge. GitHub then deletes the pull request's branch by itself. If a check fails, leave it open and ask for help; the robots keep the versions they had.

### Job 15: backups (5 minutes a month)

1. GitHub, Actions, Monthly backup, open the latest run.
2. Under Artifacts, download "gamsa-repo" (all site files). Downloads are kept for 90 days.
3. The form database is saved each month too, as a locked file in a separate private project: open [gamsa-backups, Releases](https://github.com/gamsa-au/gamsa-backups/releases) (signed in as gamsa-admin, or as an owner of gamsa-au: anyone else sees "page not found") and download the newest "gamsa-d1" file. It opens only with the backup passphrase, which is in the GAMSA vault. Copies are deleted after about three months. Keep that project private. (Until 22 Dec 2026 the locked file was a download on the public project.)
4. Save both somewhere safe outside GitHub.
5. Each run also proves the database copy can be restored: it opens the encrypted file again, loads it into a fresh, empty database and counts the rows in the four form tables. The run's log ends with "Restore test passed". If it fails, a "backup" issue opens.
6. To put the form database back after a loss (a technical job: ask someone who knows Cloudflare if you can): download the newest file from gamsa-backups (step 3), open it with the backup passphrase (`gpg --decrypt gamsa-d1-DATE.sql.gpg > gamsa.sql`), then load it into an empty D1 database called gamsa with `npx wrangler d1 execute gamsa --remote --file gamsa.sql`.

### Job 16: new PBS figures each January (5 minutes)

1. The website updates itself. The monthly robot reads the new co-payment and Safety Net amounts from the PBS (about 2 January), and every page that shows them changes, including the year and the number of scripts to reach the Safety Net. If the PBS page still shows last year's amounts, the robot changes nothing, opens a "scraper" issue and tries again each day.
2. Glance at gamsa.au/costs to check the new amounts and the year look right.
3. The printable pharmacy visit checklist needs no yearly change: it shows no Safety Net amounts. It does say a PBS script is "up to $25.00 a script, or $7.70 with a concession card". Those two amounts are frozen until the end of the decade. If one ever changes, GitHub opens a `pbs` issue. The checklist (version 2.0, 27 December 2026) is made by `tools/pharmacy_checklist.py`, not from a Word file. The amounts come from the website's own figures, so run `python3 tools/pharmacy_checklist.py`, check the page, and upload the new `static/allies/pharmacy-visit-checklist.pdf`. This is a technical job: ask someone who can run Python. The words, sources and dates are at the top of that file.

### Job 17: July two-factor check (10 minutes)

A "renewal" issue reminds you about 1 July each year and closes itself about a month later.

Check two-factor sign-in still works on GitHub, Cloudflare, VentraIP, Google and Bitwarden. Save any new recovery codes with the other GAMSA sign-ins.

**Changing the admin key: only at a handover, or if it may have leaked** (no longer yearly, Dec 2026)

1. In the GAMSA vault, open "GAMSA admin token (ADMIN\_TOKEN)", generate a new password (length 40) and save it. This is ADMIN\_TOKEN, which the robots use to read the form database (people sign in with Cloudflare instead).
2. Cloudflare, Workers & Pages, gamsa, Settings, Variables and Secrets: replace `ADMIN_TOKEN`.
3. GitHub, the repo, Settings, Secrets and variables, Actions: replace `ADMIN_TOKEN` with the same key.
4. Run Actions, Refresh site data, Run workflow. It goes red if the two keys differ. **Cloudflare only uses a new secret from its next deploy, so before running that check, save any small change on GitHub (for example a changes.json line) and wait about 5 minutes.**

### Job 18: renew the domain (10 minutes)

1. Sign in to VentraIP and find gamsa.au. GAMSA has its own VentraIP account on the GAMSA Gmail (since 19 Dec 2026): the password is in the GAMSA vault, and the sign-in code is emailed to the GAMSA Gmail.
2. Auto-renew is on (checked 12 Dec 2026). It expires about 25 Sep 2027. VentraIP invoices 14 days before and charges the credit card saved in the account. If no card is saved, it only emails, and the site goes offline if nobody pays.
3. Check a current credit card is saved in VentraIP, and watch for the invoice email in early September. **\[check the card: none was saved when the GAMSA account was made\]**
4. gamsa.au's name servers (set at VentraIP) point to Cloudflare, which runs the site's DNS since 14 Dec 2026. Leave them alone unless the site is being moved.
5. The VentraIP account's contact details (name, address and mobile) are the current keeper's own, because VentraIP needs a person's details. At a handover, the new keeper changes them to their own (VentraIP, My Profile) and adds their own card.
6. A second name, gamsa.site, is not kept. Nothing uses it, its auto-renew is off, and it stops about 25 September 2027. Nothing to do.

### Job 19: yearly clinical review (several days)

1. Read each page against the current guidelines and product information it cites.
2. Fix what is out of date (job 13).
3. Set each checked page's date and evidence in `content/review-dates.json`. The page then shows "Last reviewed" with that date.

Job 21 (every 3 months) checks the sources themselves. This yearly review is the wider read: is the page still the right advice, and is anything missing?

### Job 21: quarterly reference review (1 to 3 hours a quarter; the first one, in January 2027, takes longer)

Each page's facts are backed by numbered references. This job checks that each source still says what the page says it does. The daily link check only tells you a link is broken, and the weekly watch only spots news, so this is the one that catches a source quietly changing.

**What the robot does (about the 5th of January, April, July and October).** "Quarterly reference review" on GitHub reads every source cited on gamsa.au (about 275), directly or through an Internet Archive copy for the sites that block GitHub. It compares each one with the copy that a person last ticked off, and opens one "Needs a look: Reference review" issue (label `refreview`), which GitHub emails. The issue sorts the sources into groups:

- **The link no longer works:** find the source's new address, or another source, and update the page.
- **Changed since a person last checked it:** the source's text changed, or gamsa.au's sentences that cite it changed. The review sheet shows the new text.
- **Due for its yearly read:** nothing changed, but no one has read it for a year.
- **Not checked by a person yet:** every source, the first time (January 2027), then only sources new to the site.
- **The robot could not read it:** open the link yourself.
- **The robot could not read it, but a person checked it this year:** listed at the bottom with no tick box. Many government sites (the TGA, PBS, Health Department and the medicine finder) turn robots away, so a person's tick stands for a year unless gamsa.au's sentences that cite the source change.
- **No change:** listed at the bottom with no tick box. A person checked it and nothing changed on either side, so there is nothing to do.

**Steps.**

1. Open the issue from the email, then its **review sheet** link. For each source the sheet gives the link, why it is listed, any new text on the source, and every sentence on gamsa.au that cites it, with the page and the reference number.
2. Open the source and check that each sentence still matches it. For a long document (for example the AusPATH standards or a product information), go straight to the part named in the reference, such as a page or section number.
3. If a sentence no longer matches, fix the page (job 13) and update the reference's details and "Accessed" date. Clinical changes need someone with clinical knowledge, ideally a registered pharmacist, as in job 12.
4. Tick the source's box in the issue. You can tick a few at a time over the quarter.
5. Close the issue when you are done. Anything not ticked is listed again next quarter.

The ticks are saved at the next quarter's run. From then on, the robot compares each source with what was there when you ticked it, so later reviews list only what changed. To make a review straight away (for example after a big change to the site), go to Actions, Quarterly reference review, Run workflow. If the robot itself stops with an error, an issue called "Needs a look: the quarterly reference review stopped with an error" opens: run it again the same way, and if it fails twice, it needs a developer.

## Saved for later: finished pages that are not on the site

Four finished pages were left out of the December 2026 redesign on purpose. They have never been on gamsa.au. Nothing was thrown away: the wording, references, Easy Read guides, menu places, search words and links are all in the repo's `saved` folder, one folder per page. Nothing in `saved` is built or published.

| Page | Folder | What it covers |
| --- | --- | --- |
| Gender-affirming surgery in South Australia | `saved/surgery` | What is done in Adelaide, public hospitals, costs, Medicare, insurance, super, the usual steps |
| Updating your name and gender | `saved/documents` | Medicare, legal name, birth certificate, driver licence, passport. Has an Easy Read guide |
| My Health Record and your privacy | `saved/my-health-record` | What the record shows, keeping things out, who can see it, ages 14 to 17. Has an Easy Read guide |
| Affirming your gender without medicine | `saved/without-medicine` | Binding, tucking, packing and padding, voice, hair removal, under 18 |

**To put one back:** open `saved/README.md` in the repo. It has one command that does it all on a computer, and the same steps for the GitHub website. The page comes back as a draft, so it cannot go live until someone has checked every fact, price and link again (they date from December 2026) and taken the draft line out. To just read one, open `wording.md` in its folder. The code these pages need (layout, icons, Easy Read button) is still in the site, and `put-back.json` in each folder holds the menu place, the search words and every sentence on other pages that linked to it. The hub's Handover tab has the same list, with links.

**Also held:** the page for Aboriginal and Torres Strait Islander people, which waits for a First Nations reviewer (hub item FN-1). It is not in the repo.

## What depends on Claude today

The website and its robots need no AI. What depends on Claude is the people work around them: making releases, drafting wording, reading alerts, and keeping the hub. Each has a by-hand replacement.

| Part | What Claude does now | Without Claude |
| --- | --- | --- |
| Releases | When Ted asks: makes the change on a branch and opens a pull request (the full check, about 5 minutes, runs on GitHub), then merges it once Ted approves | Edit on the GitHub website (job 13). The robot checks after each change still run |
| Wording and clinical checks | Drafts wording, checks sources, writes and syncs Easy Read guides | A pharmacist does it (jobs 13, 19 and 21) |
| Scheduled Claude runs | None since 21 Dec 2026. The daily watch and the monthly check that ran on Ted's Mac were retired, because the GitHub robots already do their checks and email what needs a person. Claude now works only when Ted asks (for example to draft a reply or page wording) | Jobs 1, 2, 4 and 12. The Monday digest covers the rest |
| Inbox triage | Summarises form entries and drafts replies | gamsa.au/admin (job 3) |
| After-release steps | Checks the live site after a release | The "Live check after release" robot, which also tells Bing which pages changed and writes the release into the hub. Google re-reads the sitemap by itself |
| Outreach emails | Drafts emails in Gmail; Ted sends | Ted writes and sends; keep a simple list |
| Design, diagrams, printables | Builds and brands them with tools on the Mac | A developer or designer; or edit the Word masters and save as PDF |
| GitHub and Cloudflare settings | Changes settings for Ted and logs each one | A person with account access, using the click guides in the GAMSA folder |

**Work that exists only on Ted's Mac.** The `repo` folder holds changes not yet on GitHub, such as the held Aboriginal and Torres Strait Islander page. If Claude stops, that work stays on the Mac. Before a handover, either release it or note what it is (see "Handing it over").

### The hub

The hub is GAMSA's to-do list, check board and notes.

Since 12 Dec 2026 the hub is part of the website, at **gamsa.au/admin/hub**, next to this guide (gamsa.au/admin/guide) and the review inbox (gamsa.au/admin). Its lists are kept in the site's own database and it makes no AI calls, so it keeps working without Claude. 
- **Today:** what needs a person now, with steps.
- **What's coming:** the plan for the next months, and an ideas list.
- **Checks:** what runs by itself, with live results from GitHub, and the yearly checks.
- **Downloads:** every file on the site, with links.
- **Handover:** start here, pages saved for later, how the site is built, and the rules.
- **History:** releases, finished tasks and, under "Old records", every older note.

**Signing in:** the admin pages sit behind Cloudflare Access, in an app called "GAMSA admin". You sign in with a one-time code emailed to you (or a Cloudflare login), and it stays signed in for 24 hours. Only the GAMSA Gmail is allowed today. To let a backup person in, add their email to the "GAMSA admin" policy (Cloudflare, Zero Trust, Access). They then sign in with an emailed code and need no Cloudflare account.

![The hub, at gamsa.au/admin/hub behind a Cloudflare sign-in: what updates itself and what needs a person. Updates itself: form entries, downloads and outreach visits, supply data, and robot check results. A person keeps: to-do lists and plans, notes and handover pages, outreach email tracking, and yearly dates. Google search figures are in Search Console, if you want them.](handover-pictures/5-hub-parts.svg)
- **Updates itself:** form entries, downloads and outreach visits, supply data and robot check results, all read from the site's own database and GitHub.
- **Still by hand:** the to-do lists, notes and plans, and outreach tracking. Google search figures are not kept in the hub: open Search Console when you want them. Web traffic and page speed come from the weekly visitor robot (Dec 2026), and the July and domain dates from the renewal robot.

This guide is on the site too. The copy it shows is docs/handover-guide.md in the repo, so edit that file like any page (job 13). The accounts section below is the exception: it is kept only behind the sign-in, and you change it with the "Change this part" box on gamsa.au/admin/guide.

## Handing it over

How a new keeper gets into the accounts is not written here, because this file is public. It is in the next section, "Accounts and access to hand over", at gamsa.au/admin/guide. Do that part first, then these steps.

**Before the day (Ted)**

1. Choose the new keeper: ideally a registered pharmacist, or a health organisation with one. Let them read this guide first.
2. Check every GAMSA login is in the GAMSA vault, and that its notes are up to date.
3. Finish or write down what is still open: the hub's Today page, and any work that exists only on Ted's Mac.

**The day (the new keeper, with Ted there if possible)**

1. Get in to the GAMSA vault, and read its first note.
2. **GAMSA Gmail:** sign in, change the password, and put in your own recovery phone and email. This account is the login for almost everything else. Save the new password in the vault.
3. **GitHub:** sign in as gamsa-admin, then add your own GitHub account as an owner of gamsa-au. Or keep using gamsa-admin.
4. **Cloudflare:** sign in with the GAMSA Gmail. Under Manage account, Members, invite yourself. Then add your email to the "GAMSA admin" sign-in policy (Zero Trust, Access), so gamsa.au/admin lets you in.
5. **VentraIP:** change the contact details to your own and save your own payment card (job 18). To change the legal owner of gamsa.au, ask VentraIP for a Change of Registrant.
6. **Resend:** make a new key, so you can reply as enquiries@gamsa.au (job 4).
7. **Search Console and Bing Webmaster Tools:** add yourself as an owner.

**Ted steps out (the same week)**

1. In the GAMSA Gmail, under Settings, Forwarding, turn off the copy to Ted's own Gmail. Then take the GAMSA filters and the enquiries@ address out of that Gmail.
2. Change how the vault opens, so that only you can open it.
3. Change the admin key (job 17), and the backup passphrase (GitHub secret `BACKUP_PASSPHRASE`). Keep the old passphrase in the vault for three months, because older backups still need it.
4. Remove Ted's own GitHub login from gamsa-au, and any AI tool's access to the GitHub and Cloudflare accounts, unless you want to keep it.
5. Change the names on the site: the About page (`content/about.json`) and the disclaimer (`content/disclaimer.json`; job 13). If the new person is not a pharmacist registered in South Australia, also change "Run by a pharmacist" on the home page (in `sitegen/pages.py`). Other pages carry no name.

**The first week (the new keeper)**

1. Read "Start here" and "Every recurring job", then look through the hub.
2. Make one tiny wording change (job 13) and watch it go live.
3. Open a test issue on GitHub, check the email reaches the GAMSA Gmail, and close it.

**If Ted can't do the handover,** there are three choices:

- **Hand it on:** a new keeper follows the steps above.
- **Pause it:** use the offline switch (see "Site notices and the offline switch"). Every page then shows a maintenance notice until someone takes over.
- **Close it:** turn off auto-renew for gamsa.au at VentraIP. The site stops when the name runs out, about 25 September each year.

Nobody should change medicine wording without a pharmacist.

## Accounts and access to hand over

*This part names every account and who holds it, so it is not kept in this public file. Read and change it at gamsa.au/admin/guide, behind the admin login.*

## Skills a successor needs

The successor needs a pharmacist's judgement more than technical skill. A web developer can be brought in for a few hours a year. **\[check: hours are a guess\]**

**Must have**

- Clinical judgement, ideally a pharmacist: reading product information, PBS changes and guidelines, and deciding what a page should say.
- Plain-language writing, including Easy Read.
- Comfort with websites: GitHub (issues, Actions, editing a file, merging a pull request), the Cloudflare dashboard (rollback, secrets, the database console for reading) and Gmail.
- Care with text files: keeping every quote mark and comma in place when editing.
- Privacy care: feedback emails, pharmacists' names and Ahpra numbers never go into a GitHub issue, because the repo is public.
- Security habits: GAMSA logins kept only in the GAMSA vault, and two-factor sign-in on every account. Never make an "app password" for the GAMSA Gmail, because it gets round two-factor sign-in.

**Bring in when needed**

- A web developer (Python, JavaScript, GitHub Actions, Cloudflare Pages) when a robot breaks because a source website changed, for design changes, or for new features.
- A designer for new printables or diagrams.

## Hard without AI, and simpler ways

Four parts would be hard for one person without AI.

| Hard part | Why | Simpler way |
| --- | --- | --- |
| Robots break when a source site changes | Fixing them needs code | Hire a developer. Meanwhile the site shows the date of its last good check |
| Keeping Easy Read guides in step | A tool tracks which guide matches which page | Read the Easy Read guide whenever its page changes. The build warning is only a reminder |
| 30 printables (PDFs) | Built and branded with tools on Ted's Mac. Only the pharmacy visit checklist has its own script in the repo (job 16) | Edit the Word masters and save as PDF. Consider fewer printables |
| Diagrams on pages | Drawn by code from definitions in the content files | Numbers can be edited in the file. New diagrams need a developer, or leave them out |

## Guesses to check

Each **\[check\]** above is listed here. Take one off once it is confirmed, and change the guide to match.

- [ ] Time needed: about an hour a week plus page edits, and a developer for a few hours a year.
- [ ] A credit card is saved in VentraIP for the auto-renew of gamsa.au.
- [ ] The clinical review of every page is yearly.
- [ ] Who can sign in to the GAMSA Gmail (how mail reaches it was checked on 12 Dec 2026: see job 4).
- [ ] Whether Bing Webmaster Tools is set up.
- [ ] Name a backup person. None yet (hub item HO-1).
- [ ] Whether GAMSA has social media accounts (for example Facebook or LinkedIn) to hand over.
