/* GAMSA saved copies (Dec 2026, Ted's choice 21 Dec 2026: "if the site goes down, returning visitors see a saved copy").
   Pages still come from gamsa.au as usual. Each good page a visitor opens is also kept in their own browser (the last
   30 pages, and the /js and /fonts files they use). If gamsa.au then can't be reached (no connection to it, a server
   error, or no answer within 10 seconds), a page opened before is shown from that copy, with a strip at the top giving
   the date it was saved. A page never opened shows a short "can't be reached right now" page instead.
   Nothing here is sent anywhere. Forms, downloads, /api and /admin are never touched. Discreet browsing and Quick exit
   tell this worker to forget everything (message "forget"). site-config.json "savedCopy": false switches it off:
   build.py then writes a sw.js that deletes the saved copies and removes itself.
   Change V when the way pages are saved changes, so old copies are dropped. */
"use strict";
const V = "gamsa-v1", PAGES = V + "-pages", FILES = V + "-files", MAXPAGES = 30, MAXFILES = 80, WAIT = 10000;
let forgotten = false;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k.startsWith("gamsa-") && !k.startsWith(V + "-")) await caches.delete(k);
  await self.clients.claim();
  // the page that started this worker loaded before it was running: keep a copy of it now
  for (const c of await self.clients.matchAll({type: "window", includeUncontrolled: true})) {
    const u = new URL(c.url);
    if (isPage(u)) await savePage(u).catch(() => {});
  }
})()));

self.addEventListener("message", (e) => {
  if (e.data !== "forget") return;
  forgotten = true;
  e.waitUntil(forget());
});
async function forget() {
  for (const k of await caches.keys()) if (k.startsWith("gamsa-")) await caches.delete(k);
  await self.registration.unregister();
}

// this site's own pages only: not /api, /admin or Cloudflare's own paths, and not files such as PDFs (downloads)
function isPage(u) {
  return u.origin === location.origin && !/^\/(api|admin|cdn-cgi)(\/|$)/.test(u.pathname) &&
    (!/\.[A-Za-z0-9]+$/.test(u.pathname) || /\.html$/.test(u.pathname));
}
const isFile = (u) => u.origin === location.origin && /^\/(js|fonts)\//.test(u.pathname);
const keyOf = (u) => u.origin + u.pathname;

self.addEventListener("fetch", (e) => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || forgotten) return;
  if (r.mode === "navigate" && isPage(u)) e.respondWith(page(e, u));
  else if (isFile(u)) e.respondWith(file(e, u));
});

// A real page of the site: answered 200 with HTML, not redirected, and it drew its page (so the maintenance page
// shown by the "offline" switch, error pages and sign-in pages are never kept).
async function good(res) {
  if (!res || res.status !== 200 || res.type !== "basic" || res.redirected ||
      !/text\/html/.test(res.headers.get("content-type") || "")) return false;
  return /class="view on[ "]/.test(await res.clone().text());
}
async function keep(key, res) {
  if (forgotten || !(await good(res))) return;
  const c = await caches.open(PAGES);
  await c.put(key, res);
  await trim(c, MAXPAGES);
}
async function savePage(u) {   // fetch a page the visitor already has open and keep it, with the /js files it uses
  const res = await fetch(keyOf(u), {credentials: "same-origin"});
  const html = (await good(res)) ? await res.clone().text() : "";
  if (!html) return;
  await keep(keyOf(u), res);
  const c = await caches.open(FILES);
  for (const m of html.matchAll(/<script[^>]+src="(\/js\/[^"]+)"/g))
    if (!(await c.match(m[1]))) await c.add(m[1]).catch(() => {});
}
async function trim(c, max) {   // oldest first: a page is put back at the end each time it is opened
  const k = await c.keys();
  for (let i = 0; i < k.length - max; i++) await c.delete(k[i]);
}

async function page(e, u) {
  const key = keyOf(u);
  let timer;
  const net = fetch(e.request).then((res) => { e.waitUntil(keep(key, res.clone()).catch(() => {})); return res; });
  net.catch(() => {});
  const slow = new Promise((ok) => { timer = setTimeout(ok, WAIT, "slow"); });
  try {
    const first = await Promise.race([net, slow]);
    if (first !== "slow") {
      clearTimeout(timer);
      return first.status >= 500 ? (await saved(key)) || offline(first.status) : first;
    }
    const s = await saved(key);   // no answer within 10 seconds: show the saved copy, if there is one
    if (s) return s;
    const res = await net;
    return res.status >= 500 ? offline(res.status) : res;
  } catch (err) {                 // no connection to gamsa.au at all
    clearTimeout(timer);
    return (await saved(key)) || offline(0);
  }
}

async function file(e, u) {
  const c = await caches.open(FILES);
  if (/^\/js\//.test(u.pathname)) {   // /js files have their contents' hash in their names: a kept copy is always right
    const hit = await c.match(e.request);
    if (hit) return hit;
  }
  try {
    const res = await fetch(e.request);
    if (res.ok && res.type === "basic" && !forgotten) {
      const copy = res.clone();
      e.waitUntil(c.put(e.request, copy).then(() => trim(c, MAXFILES)).catch(() => {}));
    }
    return res;
  } catch (err) {
    const hit = await c.match(e.request);
    if (hit) return hit;
    throw err;
  }
}

const esc = (s) => String(s).replace(/[&<>"']/g, (ch) => "&#" + ch.charCodeAt(0) + ";");
function day(d) {
  try {
    return d.toLocaleDateString("en-AU", {day: "numeric", month: "long", year: "numeric", timeZone: "Australia/Adelaide"});
  } catch (err) {
    return d.toDateString();
  }
}

// The saved copy, with a dated strip at the top of the page (the same strip style as the site's own notices).
async function saved(key) {
  const c = await caches.open(PAGES), res = await c.match(key);
  if (!res) return null;
  const when = new Date(res.headers.get("date") || NaN), d = isNaN(when) ? "" : " on " + esc(day(when));
  const note = '<div class="site-notice saved-copy" role="status"><strong>Saved copy.</strong> gamsa.au can\u2019t be reached ' +
    "right now, so this is the copy of this page that your browser saved" + d + ". Some details may have changed since then. " +
    '<a href="' + esc(new URL(key).pathname) + '">Try again</a></div>';
  const html = (await res.text()).replace(/<main\b[^>]*>/, (m) => m + "\n" + note);
  const h = new Headers(res.headers);
  ["content-length", "content-encoding", "etag", "last-modified"].forEach((n) => h.delete(n));
  h.set("cache-control", "no-store");
  return new Response(html, {status: 200, headers: h});
}

// No saved copy of this page: a short page of its own (no outside files, light and dark).
async function offline(status) {
  let list = "";
  try {
    const c = await caches.open(PAGES), keys = await c.keys(), items = [];
    for (const k of keys.slice(-12).reverse()) {
      const t = ((await (await c.match(k)).text()).match(/<title>([^<]*)<\/title>/) || [])[1] || new URL(k.url).pathname;
      items.push('<li><a href="' + esc(new URL(k.url).pathname) + '">' + t.split(" \u00b7 ")[0] + "</a></li>");
    }
    if (items.length) list = "<p>Pages your browser saved from earlier visits:</p><ul>" + items.join("") + "</ul>";
  } catch (err) { /* nothing saved */ }
  const body = `<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>gamsa.au can\u2019t be reached right now</title>
<style>
  body{margin:0;background:#F6F8FA;color:#10181F;font:17px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;}
  main{max-width:560px;margin:8vh auto;padding:32px 28px;background:#fff;border:1px solid #DCE3E8;border-radius:18px;}
  .logo{margin-bottom:20px;font-weight:700;color:#0B5D7A;font-size:15px;}
  h1{font-size:26px;line-height:1.25;margin:0 0 12px;color:#0B5D7A;}
  p{margin:0 0 14px;} ul{margin:0 0 14px;padding-left:22px;} li{margin-bottom:6px;}
  a{color:#0B5D7A;} .small{font-size:15px;color:#4A5966;margin-top:20px;}
  @media (prefers-color-scheme:dark){body{background:#0E161C;color:#E8EEF2;} main{background:#15212A;border-color:#2A3A46;}
    h1,.logo,a{color:#7CC8E4;} .small{color:#B3C0CA;}}
</style></head>
<body><main>
<div class="logo">Gender-Affirming Medicines<br>South Australia</div>
<h1>gamsa.au can\u2019t be reached right now</h1>
<p>This page isn\u2019t saved in your browser yet, and the site isn\u2019t answering. Please <a href="">try again</a> in a few minutes.</p>
${list}
<p>In the meantime:</p>
<ul>
<li>For questions about your medicines, talk to your pharmacist or prescriber.</li>
<li>For current medicine shortages, see the <a href="https://apps.tga.gov.au/prod/msi/search">TGA medicine shortage reports database</a>.</li>
<li>In an emergency, call 000.</li>
</ul>
<p class="small">GAMSA: <a href="mailto:enquiries@gamsa.au">enquiries@gamsa.au</a></p>
</main></body></html>`;
  return new Response(body, {status: 503, headers: {"content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-gamsa-offline": String(status)}});
}
