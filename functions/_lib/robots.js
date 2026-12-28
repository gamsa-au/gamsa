// Dec 2026 (Ted: "how can we exclude robots from all counts?"): one robot test for the download counter (download.js) and
// the outreach-link counter (api/ref.js). It only decides whether to count: nothing it looks at is stored.
// Visits and page views come from Cloudflare Web Analytics, which has its own robot filter (tools/traffic.py asks for bot: 0).

// Names that robots, link previewers, scripts and our own check tools ("gamsa") give themselves. No browser in use today
// says "compatible;".
const NAME = new RegExp("bot|crawl|spider|slurp|preview|monitor|headless|lighthouse|compatible;|externalhit|scanner|curl|wget|" +
  "python|httpx|go-http|okhttp|axios|undici|node-fetch|libwww|java\\/|gamsa", "i");
// The iPhone that Chrome's developer tools pretend to be. A crawler uses it too: on 27 and 28 Dec 2026 it fetched files from
// Malaysia, Japan, Korea and the US within hours. Real iPhones moved on from iOS 13.2.3 in December 2019.
const TOY_PHONE = /iPhone OS 13_2_3 like/;
// Chrome and Edge have sent a Sec-Fetch-Mode header with every https request since 2019; a script using their name often has not.
const CHROME = /Chrome\/(8\d|9\d|\d{3})\./;

// Networks of hosting companies (their number on the internet, checked against Cloudflare Radar on 28 Dec 2026). People are
// not on them, apart from a few VPNs and workplace web filters. Left out on purpose, because people do come through them:
// Cloudflare 13335, Akamai 36183 and Fastly 54113 (iCloud Private Relay), Apple 714, and the VPN hosts M247 and Datacamp.
export const HOSTING = new Set([
  16509, 14618,                 // Amazon
  396982, 15169, 19527,         // Google
  8075,                         // Microsoft (also opens the links in emails to check them)
  31898,                        // Oracle
  14061, 63949, 20473,          // DigitalOcean, Linode, Vultr
  16276, 24940, 213230, 51167, 12876, 8560,   // OVH, Hetzner, Contabo, Scaleway, IONOS
  60781, 28753, 30633, 36352,   // Leaseweb, ColoCrossing
  132203, 45090,                // Tencent
  45102, 37963,                 // Alibaba
  136907, 55990,                // Huawei
  396986, 138699, 32934,        // ByteDance, Meta
]);

export function isRobot(request) {
  const h = request.headers, ua = h.get("User-Agent") || "";
  return !ua || NAME.test(ua) || TOY_PHONE.test(ua) || (CHROME.test(ua) && !h.get("Sec-Fetch-Mode")) ||
    HOSTING.has(Number(request.cf && request.cf.asn));
}

// Did a page of this site ask for it? Browsers since 2023 say so themselves; older ones only give the page's address.
export function fromOwnPage(request) {
  const site = request.headers.get("Sec-Fetch-Site");
  if (site) return site === "same-origin";
  return (request.headers.get("Referer") || "").startsWith(new URL(request.url).origin + "/");
}
