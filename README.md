# Gender-Affirming Medicines South Australia (GAMSA)

Patient information site at https://gamsa.au: supply and shortages, PBS costs, doses, how to use each form,
monitoring, plus pages for clinicians, pharmacists, parents and allies. South Australian focus.

This file is the map for whoever works on the code. The day-to-day running jobs (alert emails, form entries,
yearly tasks, accounts) are in [docs/handover-guide.md](docs/handover-guide.md), which is also shown, with the
private accounts section, at gamsa.au/admin/guide. Rebuilding GAMSA on a new Cloudflare account: [SETUP.md](SETUP.md).

## How it is built

```
content/*.json     page text, references and figure definitions, written and reviewed by hand (see "Which file holds which page")
data/*.json        supply, PBS and run data written by the robots (data/manual.json is the hand-kept overlay)
template.html      the page shell, all the styling and the site script (design changes go here)
build.py           template + content + data  ->  dist/ (the hosted site), preview.html, index.html
figures.py         draws the infographics from the figure definitions in content/
levels.py          fills the blood-test target tables from content/monitoring-levels.json
easy_sync.py       keeps each Easy Read guide in step with its full page (build warns when one is out of step)
explore_page.py    the walk-round 3D clinic at /explore: explore/page.html + static/explore/ (three.js, MIT)
site-config.json   public settings: the Turnstile site key for the forms, the site notice and the offline switch
static/            copied into dist/ as is: printables (guides/, clinicians/, allies/), fonts, icons, share images, _redirects
functions/         Cloudflare Pages Functions: the forms, the admin area, download counts (see "Hosting")
workers/helper/    gamsa-helper, a small Cloudflare Worker: starts the robots on time and files email (its own README)
scraper/           the robots' data jobs (TGA supply, PBS costs and premiums, links, product information, watch)
tools/             checks (site_check.py, live_check.py, extra_checks.py, ...) and the analytics, expiry and brand tools
docs/              the handover guide and its pictures
```

`python3 build.py` writes `dist/`: one real HTML page per address, the shared site script (`dist/js/app.<hash>.js`,
cached for a year), each page's own text (`dist/js/t/`), `sitemap.xml`, `feed.xml`, `robots.txt`, `llms.txt` and
`_headers` (security headers and the Content-Security-Policy). `preview.html` is a single file for viewing on a computer;
`index.html` is a fragment for claude.ai previews. Cloudflare runs `build.py` on every push, so the committed `dist/`
can lag behind and does not matter.

PBS amounts are never typed into pages: write `{{PBS:general_copay}}`, `{{PBS:conc_copay}}`, `{{PBS:sn_general}}`
or `{{PBS:sn_conc}}` and the build fills them from `pbsFigures` in `content/costs.json`, which the monthly robot updates.
The build stops if any `{{...}}` placeholder is left in the output.

## Which file holds which page

| Page | File |
|---|---|
| Home, Supply & shortages, Medicines A–Z, community sightings, alerts | `template.html` + `data/medicines.json` (robot) + `data/manual.json` (by hand) |
| Each medicine, /medicines/... | `content/medicines.json` (one entry per medicine) |
| Doses, /doses/... | `content/dosing.json` |
| How to use your medicine, /using/... | `content/administration.json` |
| Blood tests and monitoring, /monitoring/... | `content/monitoring.json`; target levels in `content/monitoring-levels.json` |
| Costs and the PBS, /costs/... | `content/costs.json` (+ `data/premiums.json`, robot) |
| Easy Read guides, /easy/... | `content/easyread.json` |
| Where to start | `content/wheretostart.json` |
| Starting hormones (GP guide) | `content/startinghormones.json` |
| Clinician reference, /clinician-guide | `content/clinicians.json` |
| Ally guide, /ally-guide | `content/allies.json` |
| Parents and carers | `content/parents.json` |
| Pharmacy, Fertility/PrEP/surgery, Add-on therapies | `content/pharmacy.json`, `content/related.json`, `content/addons.json` |
| Health checks, Travel, Low-dose, Stopping, DIY harm reduction | `content/healthchecks.json`, `travel.json`, `lowdose.json`, `stopping.json`, `diyhormones.json` |
| Words and terms, Resources, Downloads | `content/terminology.json`, `resources.json`, `downloads.json` |
| About, Privacy, Accessibility, Disclaimer | `content/about.json`, `privacy.json`, `accessibility.json`, `disclaimer.json` |
| "What's changed" list and page dates | `content/changes.json`; "Last reviewed" dates in `content/review-dates.json` |
| Search titles and descriptions | `content/seo.json`; search words in `content/search-synonyms.json` |

The Aboriginal and Torres Strait Islander page is built but held off the site until it is approved.

## How a change goes live

- **Pull request (usual):** make the change on a branch and open a pull request. Cloudflare builds a test copy of the
  branch (behind the GAMSA sign-in) so it can be checked before merging. Merging to `main` publishes it within minutes.
- **Small fix on the GitHub website:** edit the file and commit to `main`; it goes live the same way.
- **Branches named `preview-...`** get a "Preview link" issue with the test copy's address (`preview.yml`).
- **Branches named `autofix-...`** go through the auto-fix lane (`autofix.yml`): non-clinical fixes (links, dates,
  typos, robot files) merge themselves; anything touching medicines, doses or the look is held for a person.
- After every push that changes the site, `live.yml` checks the live site and `browsers.yml` checks Safari and Firefox.

Clinical wording is always reviewed by a person before it goes live.

## Checking a change locally

```
pip install requests beautifulsoup4 rjsmin rcssmin
python3 build.py
python3 tools/site_check.py
```

`site_check.py` runs the local checks (build, links, accessibility, phones). Some parts need extra tools
(Playwright browsers, PyMuPDF) and skip themselves when those are missing. The same check runs on GitHub for every
pull request that changes the site, or by hand from Actions > Full site check (`full-check.yml`), so no particular computer is needed.

## Hosting

- **Cloudflare Pages**, project `gamsa`, connected to this repo (branch `main`), build command `python build.py`,
  output directory `dist`. Branch test copies are at `*.gamsa-clh.pages.dev`, behind Cloudflare Access.
- **Pages Functions** (`functions/`):
  - `api/feedback.js`, `api/pharmacy.js`, `api/reports.js`: the feedback form, pharmacist stock reports and patient sightings
    (Turnstile spam check). `api/ref.js` counts outreach tags (`?ref=`), `api/csp-report.js` collects blocked-content reports,
    `api/admin.js` is the robots' entrance (needs `ADMIN_TOKEN`). `api/_middleware.js` adds the security headers.
  - `admin/`: the admin area (gamsa.au/admin, /admin/hub, /admin/guide), behind Cloudflare Access (app "GAMSA admin",
    checked again in `_lib/access.js`).
  - `guides/`, `clinicians/`, `allies/`: serve the printables and count downloads (numbers only, no visitor data).
  - `feed.js`: a shortage feed for chosen medicines (`/feed?m=...`).
- **D1 database** `gamsa` (binding `DB`): form entries, sightings, download counts, the hub and the private part of the
  handover guide. Tables are in `functions/schema.sql`; the hub tables are created by `functions/_lib/hubstore.js`.
- **gamsa-helper Worker** (`workers/helper/`): starts the scheduled robots on time every 15 minutes, and files
  email to enquiries@ and updates@gamsa.au into the admin inbox. See `workers/helper/README.md`.
- **Outside services:** Cloudflare Web Analytics (cookieless) and Turnstile. Nothing else is loaded by the pages.

### Secrets and settings (names only; the values are in the GAMSA password vault)

| Where | Name | What |
|---|---|---|
| Cloudflare Pages `gamsa` | `TURNSTILE_SECRET`, `ADMIN_TOKEN` | Form spam check; the robots' key (must match GitHub's copy) |
| Cloudflare Pages `gamsa` | `ACCESS_TEAM`, `ACCESS_AUD` (optional) | Override the Access team and app id written in `functions/_lib/access.js` |
| Cloudflare Worker `gamsa-helper` | `GITHUB_TOKEN`, `FORWARD_TO` | Starts the robots; where enquiries are forwarded |
| GitHub Actions secrets | `ADMIN_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (D1 Edit), `CLOUDFLARE_ANALYTICS_TOKEN`, `BACKUP_PASSPHRASE`, `HEALTHCHECKS_URL` (optional, unused) | Inbox check, backups, visitor totals |
| GitHub Actions variable | `CLOUDFLARE_ANALYTICS_SITE_TAG` | Which Web Analytics site to read |
| `site-config.json` (public) | `turnstileSiteKey` | The Turnstile site key |

`tools/expiry.py` (weekly) warns a month before the tokens, the domain or the certificate run out.

## Robots (.github/workflows)

Times are UTC (Adelaide is 9.5 h ahead, 10.5 h in summer). The scheduled ones are started on time by gamsa-helper;
GitHub's own timer is the back-up. Most open an issue when something is wrong and close it themselves once fixed
(`recheck.yml`); `pbs`, `pi` and watch issues need a person.

| File | When | What it does |
|---|---|---|
| `refresh.yml` | daily 19:00; monthly part on the 1st at 19:30 | TGA supply data, inbox check, data check, rebuild, commit, `data/status.json`, weekly clinical-update watch (Sundays). Monthly: PBS costs and premiums, outside links, product information, 12-month form clean-up. Issues: `scraper`, `inbox`, `pbs`, `links`, `pi`, `watch`, `watchfail`, `watchhand` |
| `uptime.yml` | every 15 minutes | Loads `/`, `/supply`, `/medicines`; opens or closes a `down` issue |
| `recheck.yml` | after each uptime check | Re-runs the check behind each open problem issue and closes the fixed ones |
| `live.yml` | each push that changes the site | Waits for Cloudflare, then checks the live site (`tools/live_check.py`); `live` issue |
| `browsers.yml` | each push that changes the site; 3rd of the month | Safari (WebKit) and Firefox check; `browsers` issue |
| `weekly-digest.yml` | Monday about 09:00 Adelaide | One summary issue of the week's failed runs and open problems (none in a quiet week) |
| `analytics.yml` | Monday | Weekly visitor totals into `data/analytics.json` |
| `monthly-check.yml` | 2nd of the month, 09:00 Adelaide | Scripted monthly checks; `monthly` issue |
| `d1-backup.yml` | 2nd of the month | Encrypted copy of the database plus a zip of the repo, kept 90 days as run downloads |
| `expiry.yml` | weekly | Renewal reminders (`renewal` issue) |
| `on-time-gate.yml` | called by the others | Stops a late GitHub-timer run when gamsa-helper already started that job |
| `preview.yml` | push to a `preview-` branch | Posts the test copy's link |
| `autofix.yml` | pull request from an `autofix-` branch | The auto-fix lane for non-clinical fixes |
| `full-check.yml` | each pull request that changes the site; or by hand | The full local check (`tools/site_check.py`, about 25 minutes) on a GitHub machine |

GitHub emails the people watching the repo about every new issue.

## Data rules

The robots only change `data/` and the `pbsFigures` block in `content/costs.json`. A robot that cannot read its source
changes nothing, and `scraper/check.py` stops a build when data and content disagree. Corrections to scraped data go in
`data/manual.json`.
