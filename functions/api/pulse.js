// /api/pulse (Dec 2026) — the numbers for the GAMSA phone widget: visits, page views and downloads per day for the last
// 14 days, and which files. Totals only: no pages, places, outreach links or anything about a visitor. Open to anyone
// with the address (a widget can't sign in), so nothing private may ever be added here.
import { json } from "../_lib/util.js";
import { widgetData } from "../_lib/traffic.js";

export async function onRequestGet({ env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  const res = json({ ok: true, at: new Date().toISOString(), ...(await widgetData(env)) });
  res.headers.set("Cache-Control", "public, max-age=300");
  return res;
}
