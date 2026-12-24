// Admin sign-in emails (Dec 2026). Each new sign-in to gamsa.au/admin is written to the database table
// "admin_signins" by the admin pages (functions/_lib/signins.js). Every 15 minutes this Worker emails Ted about any
// new rows: who signed in, when, and roughly where from.
//
// SIGNIN_ALERTS_UNTIL (wrangler.toml) says how long the emails go on. Ted first asked for 30 days from the account
// move; on 21 Dec 2026 he chose to keep them, so it is set to "always". A date instead stops them after that time:
// new rows are then only kept in the table, not emailed. The rows are deleted after 12 months by the monthly
// clean-up (functions/api/admin.js, "signins").
//
// Sending uses the SEND_EMAIL binding (wrangler.toml). It can only send to a verified Email Routing destination,
// so it goes to FORWARD_TO (the GAMSA Gmail, a secret), which forwards to Ted.

export const FROM = "signin-alerts@gamsa.au";
const BATCH = 20;   // at most this many emails per 15-minute tick

const oneLine = (s, n = 200) => String(s == null ? "" : s).replace(/[\r\n\t]+/g, " ").trim().slice(0, n);
const ascii = (s) => oneLine(s).replace(/[^\x20-\x7e]/g, "?");

export function adelaide(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return oneLine(iso);
  return d.toLocaleString("en-AU", { timeZone: "Australia/Adelaide", weekday: "short", day: "numeric", month: "short",
    year: "numeric", hour: "numeric", minute: "2-digit" });
}

// The whole email as text (RFC 5322), ready for EmailMessage.
export const always = (until) => /^(always|forever)$/i.test(String(until || "").trim());

export function signinEmail(row, to, untilIso, id = "") {
  const who = oneLine(row.email) || "someone";
  const place = [oneLine(row.city, 80), oneLine(row.country, 10)].filter(Boolean).join(", ") || "unknown";
  const lines = [
    "Someone signed in to the GAMSA admin area (gamsa.au/admin).",
    "",
    "Who:     " + who,
    "When:    " + adelaide(row.at) + " (Adelaide time)",
    "Where:   " + place + (row.ip ? " (internet address " + oneLine(row.ip, 60) + ")" : ""),
    "Browser: " + (oneLine(row.agent, 200) || "unknown"),
    "",
    "If you expected this, there is nothing to do.",
    "If you don't recognise it: sign in to Cloudflare, open Zero Trust > Access > Applications > GAMSA admin,",
    "take that address off the policy, and change the password of that email account.",
    "",
    always(untilIso)
      ? "To stop these emails, change SIGNIN_ALERTS_UNTIL in workers/helper/wrangler.toml to a past date."
      : "These emails stop by themselves on " + adelaide(untilIso).replace(/,? \d{1,2}:\d{2}.*$/, "") + ".",
    "Every sign-in is also listed under Zero Trust > Logs > Access in Cloudflare.",
  ];
  return [
    `From: GAMSA admin <${FROM}>`,
    `To: ${ascii(to)}`,
    `Subject: GAMSA admin sign-in: ${ascii(who)}`,
    `Date: ${new Date().toUTCString()}`,
    `Message-ID: <signin-${ascii(id || Date.now())}@gamsa.au>`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=utf-8",
    "Content-Transfer-Encoding: 8bit",
    "",
    lines.join("\r\n"),
    "",
  ].join("\r\n");
}

// Called from the 15-minute timer. EmailMessage is passed in (from "cloudflare:email") so tests can run in Node.
export async function signinAlerts(env, now, EmailMessage) {
  if (!env.DB) return;
  let rows;
  try {
    rows = (await env.DB.prepare("SELECT rowid AS id, email, iat, at, country, city, ip, agent FROM admin_signins " +
      "WHERE sent = 0 ORDER BY at LIMIT " + BATCH).all()).results || [];
  } catch (e) {
    if (/no such table/i.test(String((e && e.message) || e))) return;   // nobody has signed in on this database yet
    throw e;
  }
  if (!rows.length) return;
  const until = env.SIGNIN_ALERTS_UNTIL || "";
  const mark = (id, sent) => env.DB.prepare("UPDATE admin_signins SET sent = ?1 WHERE rowid = ?2").bind(sent, id).run();
  if (!always(until) && !(Date.parse(until) > now.getTime())) {   // past the date (or none set): keep, don't email
    for (const r of rows) await mark(r.id, 2);
    return;
  }
  if (!env.SEND_EMAIL || !env.FORWARD_TO) { console.error("sign-in emails: SEND_EMAIL or FORWARD_TO is missing; will retry"); return; }
  for (const r of rows) {
    try {   // one email that can't be sent must not hold up the others; it is tried again in 15 minutes
      await env.SEND_EMAIL.send(new EmailMessage(FROM, env.FORWARD_TO, signinEmail(r, env.FORWARD_TO, until, `${r.iat}-${r.id}`)));
      await mark(r.id, 1);
      console.log("sign-in email sent for row " + r.id);
    } catch (e) {
      console.error("sign-in email failed for row " + r.id + ": " + oneLine((e && e.message) || e));
    }
  }
}
