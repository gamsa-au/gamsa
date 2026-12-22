// Admin sign-in log (Dec 2026). Not a route: it exports no onRequest handler.
// The admin middleware calls noteSignIn() for every request that carries a valid Cloudflare Access login. A login
// is one row (email + the time the login was issued), so a whole signed-in session adds one row, not one per page.
// The gamsa-helper Worker emails Ted about new rows every 15 minutes (as long as SIGNIN_ALERTS_UNTIL in its
// wrangler.toml says; "always" since 21 Dec 2026) and marks them sent. Rows stay as a record of who signed in when,
// for 12 months: the monthly clean-up (tidy in functions/api/admin.js) then deletes them.
export const CREATE = "CREATE TABLE IF NOT EXISTS admin_signins (email TEXT NOT NULL, iat INTEGER NOT NULL, at TEXT NOT NULL, " +
  "country TEXT, city TEXT, ip TEXT, agent TEXT, sent INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (email, iat))";
let ready = null;

export async function noteSignIn(env, who, request) {
  if (!env || !env.DB || !who || !who.email || !who.iat) return;
  if (!ready) ready = env.DB.prepare(CREATE).run().catch((e) => { ready = null; throw e; });
  await ready;
  const cf = request.cf || {}, h = request.headers;
  await env.DB.prepare("INSERT OR IGNORE INTO admin_signins (email, iat, at, country, city, ip, agent) " +
    "VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)").bind(
    String(who.email).slice(0, 200), who.iat, new Date().toISOString(), String(cf.country || "").slice(0, 10),
    String(cf.city || "").slice(0, 80), String(h.get("CF-Connecting-IP") || "").slice(0, 60),
    String(h.get("User-Agent") || "").slice(0, 200)).run();
}
