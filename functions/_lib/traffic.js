// Dec 2026: reads the daily numbers behind /admin/traffic and the phone widget. Totals only, nothing per visitor.
//   counts   downloads (kind 'file', or 'direct' when not from a link on the site) and outreach links (kind 'ref'), added up by the site itself (counts.js)
//   traffic  visits and page views, saved every 3 hours by tools/traffic.py from Cloudflare Web Analytics
import { adelaideDay } from "./counts.js";

const rows = async (env, sql, ...a) => {
  try { return (await env.DB.prepare(sql).bind(...a).all()).results || []; }
  catch { return []; }                                       // the table is made by its first writer
};
export const dayBack = (n, now = Date.now()) => {            // n days before today in Adelaide
  const d = new Date(adelaideDay(now) + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() - n);
  return d.toISOString().slice(0, 10);
};

// Everything the admin page draws, for the last `days` days (today included).
export async function trafficData(env, days, now = Date.now()) {
  const since = dayBack(days - 1, now);
  const [traffic, counts, docs] = await Promise.all([
    rows(env, "SELECT day, kind, key, views, visits, est FROM traffic WHERE day >= ?1 ORDER BY day, kind, views DESC, key", since),
    rows(env, "SELECT day, kind, key, n FROM counts WHERE day >= ?1 ORDER BY day", since),
    rows(env, "SELECT data FROM hub_docs WHERE coll = 'meta' AND id = 'downloads'"),
  ]);
  const labels = {};
  try { for (const f of JSON.parse(docs[0].data).files) if (f.path && f.label) labels[f.path] = f.label; } catch { /* plain file names are used */ }
  return {
    today: adelaideDay(now), since, labels,
    days: traffic.filter((r) => r.kind === "total").map((r) => [r.day, r.views, r.visits, r.est]),
    detail: traffic.filter((r) => r.kind !== "total").map((r) => [r.day, r.kind, r.key, r.views, r.visits]),
    files: counts.filter((r) => r.kind === "file").map((r) => [r.day, r.key, r.n]),
    direct: counts.filter((r) => r.kind === "direct").map((r) => [r.day, r.key, r.n]),
    links: counts.filter((r) => r.kind === "ref").map((r) => [r.day, r.key, r.n]),
  };
}

// The short version for the phone widget: 14 days of totals and which files went out. No places, links or pages.
export async function widgetData(env, now = Date.now()) {
  const d = await trafficData(env, 14, now), name = (p) => d.labels[p] || fileName(p);
  const byDay = Object.fromEntries(d.days.map((r) => [r[0], r]));
  return {
    today: d.today,
    days: Array.from({ length: 14 }, (_, i) => {
      const day = dayBack(13 - i, now), t = byDay[day];
      return { day, visits: t ? t[2] : null, views: t ? t[1] : null, downloads: d.files.reduce((n, r) => n + (r[0] === day ? r[2] : 0), 0) };
    }),
    files: d.files.map((r) => ({ day: r[0], name: name(r[1]), n: r[2] })).sort((a, b) => (a.day < b.day ? 1 : a.day > b.day ? -1 : b.n - a.n)),
  };
}

export function fileName(path) {
  const s = String(path).split("/").pop().replace(/\.(pdf|zip)$/i, "").replace(/-/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}
