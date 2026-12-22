# Setting GAMSA up from nothing

Only needed to rebuild GAMSA on a new Cloudflare account (for example after a handover to an organisation that
wants its own). Day-to-day running is in `docs/handover-guide.md`. Names of secrets only; values live in the GAMSA
password vault, and new ones are made fresh.

## 1. Website (Cloudflare Pages)

1. Workers & Pages > Create > Pages > connect to Git > this repo. Project name `gamsa`, branch `main`,
   build command `python build.py`, output directory `dist`.
2. Add the custom domains `gamsa.au` and `www.gamsa.au`. Add a Redirect Rule sending `www.gamsa.au` to `gamsa.au`
   (301, keep the query string). Turn on Always Use HTTPS and set minimum TLS to 1.2.

## 2. Database and forms

1. Storage & databases > D1 > Create database `gamsa`. In its Console, run `functions/schema.sql` once.
   The hub tables create themselves on first use.
2. Pages `gamsa` > Settings > Bindings > D1 database: variable `DB`, database `gamsa`.
3. Turnstile > Add widget `GAMSA`, hostnames `gamsa.au` and `www.gamsa.au`, mode Managed.
   Put the **site** key in `site-config.json` (`turnstileSiteKey`).
4. Pages `gamsa` > Settings > Variables and Secrets: `TURNSTILE_SECRET` (the Turnstile secret key) and
   `ADMIN_TOKEN` (a new random string, 40 characters).

## 3. Admin area sign-in (Cloudflare Access)

1. Zero Trust > Access > Applications > Add a self-hosted app "GAMSA admin" for `gamsa.au/admin`
   (all paths under it). Login methods: one-time PIN by email. Policy: allow only the named admin emails.
2. Put the Zero Trust team address and the app's AUD tag in `functions/_lib/access.js` (or as Pages variables
   `ACCESS_TEAM` and `ACCESS_AUD`).
3. Add a second app for the branch test copies (`*.<project>.pages.dev`) with the same policy.

## 4. gamsa-helper Worker and email

Follow "Setting it up from nothing" in `workers/helper/README.md` (Worker, its two secrets, Email Routing).
Change the D1 database id in `workers/helper/wrangler.toml` to the new database's id.

## 5. GitHub

Repository secrets: `ADMIN_TOKEN` (same value as on Cloudflare), `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
(account token with D1 Edit), `CLOUDFLARE_ANALYTICS_TOKEN` (Account Analytics Read), `BACKUP_PASSPHRASE`, `BACKUP_REPO_TOKEN` (writes to the private project gamsa-au/gamsa-backups only).
Repository variable: `CLOUDFLARE_ANALYTICS_SITE_TAG` (from Web Analytics). Then run "Refresh site data" by hand:
it goes red if the two `ADMIN_TOKEN` copies differ.

## 6. Visitor totals and search engines

1. Pages `gamsa` > Metrics > Web Analytics > Enable (cookieless; no consent banner needed).
2. Google Search Console: add the Domain property `gamsa.au`, verify with the DNS record it gives, submit `sitemap.xml`.
   Bing Webmaster Tools: import from Google Search Console.

## 7. Domain security

Turn on DNSSEC in Cloudflare, then add the DS record at the domain registrar. Keep the DMARC record, with reports
going to the GAMSA mailbox.
