// Runs before every admin route: /admin, /admin/hub, /admin/guide and /admin/api/* (Dec 2026).
//
// With Cloudflare Access set up (functions/_lib/access.js has the team address), every request must carry a valid
// Access login token: Cloudflare makes the person sign in (see access.js) before the request gets here, and
// this check makes sure nothing reaches the admin area any other way (for example through gamsa.pages.dev, which is
// sent to gamsa.au/admin instead).
//
// There is no other way in: if the Access details were ever missing, the admin area stays shut (the older "paste the admin
// key" lock was removed in Dec 2026, so a leaked key opens nothing a person can read).
import { json, SECURITY_HEADERS } from "../_lib/util.js";
import { accessConfig, accessUser, ADMIN_HOST } from "../_lib/access.js";
import { noteSignIn } from "../_lib/signins.js";

const SIGN_IN = `<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>GAMSA admin</title></head>
<body><main><h1>GAMSA admin</h1><p>Your sign-in has run out or did not go through.</p>
<p><a href="https://${ADMIN_HOST}/admin">Open gamsa.au/admin</a> and sign in again.</p></main></body></html>`;

export async function onRequest(context) {
  const { request, env } = context, url = new URL(request.url);
  const api = url.pathname.startsWith("/admin/api/");
  const cfg = accessConfig(env);
  // A button on the admin page is always pressed on this site: a change sent from any other website is refused.
  if (request.method !== "GET" && request.method !== "HEAD") {
    const from = request.headers.get("Origin"), how = request.headers.get("Sec-Fetch-Site");
    if ((from && from !== url.origin) || (how && how !== "same-origin")) return json({ ok: false, error: "origin" }, 403);
  }
  context.data = context.data || {};

  if (!cfg) return api ? json({ ok: false, error: "not-configured" }, 503)
    : new Response("The admin area has no email login set up (functions/_lib/access.js).", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store", ...SECURITY_HEADERS } });
  if (url.hostname !== ADMIN_HOST) return Response.redirect("https://" + ADMIN_HOST + url.pathname + url.search, 302);
  const who = await accessUser(request, cfg);
  if (!who) {
    if (api) return json({ ok: false, error: "signin" }, 401);
    return new Response(SIGN_IN, { status: 403, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...SECURITY_HEADERS } });
  }
  context.data.admin = { via: "access", email: who.email };
  // One row per sign-in, for the sign-in emails (functions/_lib/signins.js). Never holds up the page.
  context.waitUntil(noteSignIn(env, who, request).catch((e) => console.error("sign-in log:", String((e && e.message) || e).slice(0, 200))));

  let res;
  try {
    res = await context.next();
  } catch (e) {
    console.error("admin error:", url.pathname, String((e && e.stack) || e).slice(0, 500));
    return api ? json({ ok: false, error: "server" }, 500)
      : new Response("Something went wrong. Wait a minute and reload the page.", { status: 500, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
  const out = new Response(res.body, res);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) if (!out.headers.has(k)) out.headers.set(k, v);
  out.headers.set("Cache-Control", "no-store, no-transform");
  if (!out.headers.has("Content-Security-Policy")) out.headers.set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'");
  return out;
}
