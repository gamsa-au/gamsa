// /admin/api/traffic (Dec 2026) — visits, page views, downloads and outreach links per day, for /admin/traffic.
// Totals only. Behind the admin area's lock (functions/admin/_middleware.js).
import { json } from "../../_lib/util.js";
import { trafficData } from "../../_lib/traffic.js";

export async function onRequestGet({ env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  return json({ ok: true, at: new Date().toISOString(), ...(await trafficData(env, 400)) });
}
