-- Every table in the site's database (D1 "gamsa"). You only need this to start again with an empty database: run it once in
-- the D1 console (Cloudflare dashboard → Storage & databases → D1 → gamsa → Console). tools/test_functions.mjs checks that
-- this file and the statements in the code make the same tables.
CREATE TABLE IF NOT EXISTS feedback (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  created TEXT NOT NULL,
  topic   TEXT NOT NULL,
  page    TEXT,
  message TEXT NOT NULL,
  email   TEXT,
  notified INTEGER NOT NULL DEFAULT 0,  -- set by the daily inbox step once reported
  done    TEXT                          -- Dec 2026: when "Mark done" was pressed on /admin
);

CREATE TABLE IF NOT EXISTS pharmacists (
  ahpra   TEXT PRIMARY KEY,
  name    TEXT NOT NULL,
  email   TEXT,
  state   TEXT NOT NULL,   -- pending | approved | blocked
  created TEXT NOT NULL,
  decided TEXT,
  key_hash   TEXT,         -- v19: SHA-256 of the pharmacist's report key (the key itself is never stored)
  key_issued TEXT          -- v19: when that key was made
);
CREATE TABLE IF NOT EXISTS pharmacy_reports (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  created   TEXT NOT NULL,
  ahpra     TEXT NOT NULL,
  pharmacy  TEXT NOT NULL,
  suburb    TEXT NOT NULL,
  medicine  TEXT NOT NULL,
  status    TEXT NOT NULL,
  note      TEXT,
  published INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_reports_created ON pharmacy_reports (published, created);

-- 23 Oct 2026: the prices table (v12) is no longer created here. The D1 table was dropped on 18 Oct 2026 and nothing uses it.

-- Patient sightings (v12). Anonymous: medicine, pharmacy name, suburb, what happened.
CREATE TABLE IF NOT EXISTS sightings (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  created  TEXT NOT NULL,
  medicine TEXT NOT NULL,
  pharmacy TEXT NOT NULL,
  region   TEXT NOT NULL,
  status   TEXT NOT NULL,     -- in_stock | limited_qty | out_of_stock
  note     TEXT NOT NULL,
  published INTEGER NOT NULL DEFAULT 1   -- v19: 0 = held for review (HOLD_FOR_REVIEW switch in api/reports.js)
);
CREATE INDEX IF NOT EXISTS idx_sightings_created ON sightings (created);

-- v19 (24 Oct 2026): browser reports of content the CSP blocked. Counts per day; no IP, user agent or query string.
CREATE TABLE IF NOT EXISTS csp_reports (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  day       TEXT NOT NULL,
  directive TEXT NOT NULL,
  blocked   TEXT NOT NULL,   -- site only (scheme + host) or a keyword such as inline / eval
  page      TEXT NOT NULL,   -- path only
  mode      TEXT NOT NULL,   -- enforced | report-only
  count     INTEGER NOT NULL DEFAULT 1,
  last      TEXT NOT NULL,
  UNIQUE (day, directive, blocked, page, mode)
);

-- v19.5 (7 Nov 2026): privacy-safe daily totals. kind = 'file' (key = PDF or zip path; its link was pressed
-- on gamsa.au), 'direct' (the same, opened some other way; since 29 Dec 2026) or 'ref' (key = outreach tag).
-- Only a number per day; no IP, user agent, cookie or referrer. The functions also create it themselves on first use
-- (functions/_lib/counts.js), so nothing has to be run by hand.
CREATE TABLE IF NOT EXISTS counts (
  day  TEXT NOT NULL,      -- YYYY-MM-DD (Adelaide; UTC before 28 Dec 2026)
  kind TEXT NOT NULL,      -- file | direct | ref
  key  TEXT NOT NULL,
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, kind, key)
);
-- Read the totals (D1 console or connector):
--   SELECT kind, key, SUM(n) AS total FROM counts WHERE day >= date('now','-30 days') GROUP BY kind, key ORDER BY kind, total DESC;

-- Dec 2026: copies of emails to enquiries@ and updates@gamsa.au, filed by the gamsa-helper Worker (workers/helper/src/mail.js).
CREATE TABLE IF NOT EXISTS mail (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  received    TEXT NOT NULL,
  kind        TEXT NOT NULL,       -- enquiry | alert
  to_addr     TEXT NOT NULL,
  from_addr   TEXT NOT NULL,
  from_name   TEXT,
  subject     TEXT,
  body        TEXT,
  attachments TEXT,                -- names only
  size        INTEGER,
  auth        TEXT,                -- Cloudflare's sender checks (spf, dkim, dmarc)
  message_id  TEXT UNIQUE,
  forwarded   INTEGER NOT NULL DEFAULT 0,
  status      TEXT NOT NULL DEFAULT 'new',
  done        TEXT,
  notified    INTEGER NOT NULL DEFAULT 0
);

-- Dec 2026: one row per sign-in to /admin (functions/_lib/signins.js). Deleted after 12 months.
CREATE TABLE IF NOT EXISTS admin_signins (
  email   TEXT NOT NULL,
  iat     INTEGER NOT NULL,
  at      TEXT NOT NULL,
  country TEXT,
  city    TEXT,
  ip      TEXT,
  agent   TEXT,
  sent    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (email, iat)
);

-- Dec 2026: the hub at /admin/hub (functions/_lib/hubstore.js). hub_log keeps each document as it was before a change.
CREATE TABLE IF NOT EXISTS hub_docs (
  coll    TEXT NOT NULL,
  id      TEXT NOT NULL,
  data    TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  updated TEXT NOT NULL,
  PRIMARY KEY (coll, id)
);
CREATE TABLE IF NOT EXISTS hub_log (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  at     TEXT NOT NULL,
  who    TEXT,
  coll   TEXT NOT NULL,
  doc    TEXT NOT NULL,
  op     TEXT NOT NULL,
  before TEXT,
  patch  TEXT
);

-- Dec 2026: what the gamsa-helper Worker's watchdog last saw (workers/helper/src/watchdog.js).
CREATE TABLE IF NOT EXISTS helper_watch (
  name    TEXT PRIMARY KEY,
  fails   INTEGER NOT NULL DEFAULT 0,
  alerted INTEGER NOT NULL DEFAULT 0,
  detail  TEXT,
  changed TEXT
);

-- Dec 2026: visits and page views per day, for /admin/traffic. Written every 3 hours by tools/traffic.py (GitHub robot
-- "Visitor numbers") from Cloudflare Web Analytics, read by functions/_lib/traffic.js. Totals only, nothing per visitor.
-- kind = 'total' (key ''), 'page' (path), 'from' (outside website), 'country' (two letters) or 'device'.
CREATE TABLE IF NOT EXISTS traffic (
  day    TEXT NOT NULL,    -- YYYY-MM-DD (Adelaide)
  kind   TEXT NOT NULL,
  key    TEXT NOT NULL,
  views  INTEGER NOT NULL DEFAULT 0,
  visits INTEGER NOT NULL DEFAULT 0,
  est    INTEGER NOT NULL DEFAULT 0,   -- 1 = Cloudflare only had a rounded figure for that day
  PRIMARY KEY (day, kind, key)
);
