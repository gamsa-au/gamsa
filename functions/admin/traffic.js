// /admin/traffic (Dec 2026) — visits, page views and downloads in one place: how many, which files, and on which days.
// The page is in functions/_lib/traffic_page.js; its numbers come from /admin/api/traffic (the site's own database).
// The week-by-week history comes from data/analytics.json on GitHub, like the hub's "Web traffic" line.
import { servePage } from "../_lib/adminpage.js";
import { TRAFFIC_PAGE } from "../_lib/traffic_page.js";

export function onRequestGet({ data }) {
  return servePage(TRAFFIC_PAGE, data && data.admin, { connect: ["https://raw.githubusercontent.com"] });
}
