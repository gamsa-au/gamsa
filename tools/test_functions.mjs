// Tests for the site's form handlers (functions/api): run with  node --test tools/test_functions.mjs
// Added Dec 2026 after an outside review noted that changes to functions/ never ran any tests.
// Needs Node 22.13 or later (built-in node:sqlite stands in for Cloudflare D1; nothing to install).
// The Turnstile check is faked: the token "good" passes, anything else fails. No network is used.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

import { onRequest as download } from "../functions/_lib/download.js";
import { adelaideDay } from "../functions/_lib/counts.js";
import { dayBack } from "../functions/_lib/traffic.js";
import { isRobot } from "../functions/_lib/robots.js";
import * as ref from "../functions/api/ref.js";
import * as traffic from "../functions/admin/api/traffic.js";
import * as pulse from "../functions/api/pulse.js";
import * as reports from "../functions/api/reports.js";
import * as feedback from "../functions/api/feedback.js";
import * as pharmacy from "../functions/api/pharmacy.js";
import * as admin from "../functions/api/admin.js";
import * as csp from "../functions/api/csp-report.js";
import { onRequest as adminDoor } from "../functions/admin/_middleware.js";
import { reviewPost } from "../functions/api/admin.js";
import { MAIL_TABLE } from "../functions/_lib/util.js";
import { CREATE as SIGNINS } from "../functions/_lib/signins.js";
import { ensureHubSchema } from "../functions/_lib/hubstore.js";
import { SCHEMA as WATCH } from "../workers/helper/src/watchdog.js";

// ---------- a small D1 stand-in over SQLite ----------
function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("../functions/schema.sql", import.meta.url), "utf8"));
  const prepare = (sql) => {
    let args = [];
    const st = {
      bind: (...a) => { args = a; return st; },
      run: async () => ({ success: true, meta: { changes: Number(db.prepare(sql).run(...args).changes) } }),
      first: async () => db.prepare(sql).get(...args) ?? null,
      all: async () => ({ results: db.prepare(sql).all(...args) }),
    };
    return st;
  };
  return { prepare, raw: db, batch: (list) => Promise.all(list.map((s) => s.run())) };
}
const TOKEN = "test-admin-token-of-32-characters";
const env = () => ({ DB: d1(), TURNSTILE_SECRET: "test-secret", ADMIN_TOKEN: TOKEN });
const count = (e, where) => e.DB.raw.prepare("SELECT COUNT(*) AS n FROM " + where).get().n;

// Fake Turnstile: Cloudflare says yes only to the token "good", solved on gamsa.au.
globalThis.fetch = async (url, opts) => {
  assert.match(String(url), /challenges\.cloudflare\.com\/turnstile/);
  const ok = opts.body.get("response") === "good";
  return { json: async () => ({ success: ok, hostname: "gamsa.au" }) };
};

let ipN = 0;   // a fresh visitor address per request, so the soft rate limit only bites where a test wants it
function post(path, body, { ip, type = "application/json" } = {}) {
  return new Request("https://gamsa.au" + path, {
    method: "POST",
    headers: { "Content-Type": type, "CF-Connecting-IP": ip || "203.0.113." + (++ipN % 250) + "." + ipN },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}
const daysAgo = (d) => new Date(Date.now() - d * 864e5).toISOString();
const sighting = { medicine: "Estradiol patches", pharmacy: "Corner Pharmacy", region: "Norwood", status: "in_stock", note: "", token: "good" };

// ---------- community sightings (/api/reports) ----------
test("sightings: a good report is stored, published and marked unverified", async () => {
  const e = env();
  const r = await reports.onRequestPost({ request: post("/api/reports", sighting), env: e });
  assert.equal(r.status, 200);
  assert.deepEqual(await r.json(), { ok: true, published: true, verified: false });
  assert.equal(e.DB.raw.prepare("SELECT COUNT(*) AS n FROM sightings WHERE published = 1").get().n, 1);
});

// Dec 2026 (full review S1): free text waits for a person
test("sightings: a note, an unknown medicine or an odd place name is held for review", async () => {
  for (const [change, held] of [[{ note: "Ordering more in for Thursday" }, "note"], [{ medicine: "my boss is a crook" }, "medicine"],
      [{ medicine: "patches" }, "medicine"], [{ medicine: "Estradot from Sam" }, "medicine"],
      [{ region: "ask for the tall one at the back" }, "place"], [{ pharmacy: "the staff here were very rude to me today" }, "place"],
      [{ pharmacy: "Corner <b>" }, "place"], [{ pharmacy: "ring Sam on 0412 345 678" }, null], [{ pharmacy: "Sam 0412 345 678" }, null],
      [{ pharmacy: "Smith Pharmacy staff are rude and transphobic" }, "place"], [{ region: "Norwood 0412 345 678" }, null],
      [{ region: "5067 5068" }, "place"], [{ medicine: "estradiol 0412 345 678" }, null],
      [{ pharmacy: "O\u2019Brien & Sons Pharmacy (Mt Barker)" }, "place"]]) {
    const e = env();
    const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, ...change }), env: e });
    if (!held) {   // a phone number: refused, or kept for a person, but never shown
      if (r.status === 200) assert.equal((await r.json()).published, false, JSON.stringify(change));
      assert.equal(count(e, "sightings WHERE published = 1"), 0, JSON.stringify(change));
      continue;
    }
    assert.equal(r.status, 200);
    assert.deepEqual(await r.json(), { ok: true, published: false, verified: false, held }, JSON.stringify(change));
    assert.equal(e.DB.raw.prepare("SELECT COUNT(*) AS n FROM sightings WHERE published = 0").get().n, 1);
    assert.deepEqual((await (await reports.onRequestGet({ env: e })).json()).reports, []);
  }
});
test("sightings: usual ways of writing a medicine and a suburb show straight away", async () => {
  for (const change of [{ medicine: "Estradot 50" }, { medicine: "estradiol patches 100 mcg" }, { medicine: "Primolut N" }, { medicine: "Reandron 1000mg/4mL injection" },
      { medicine: "Men's Regaine Extra Strength" }, { medicine: "Femoston 2/10" }, { medicine: "Estalis Sequi" }, { medicine: "Diphereline" },
      { region: "Norwood 5067" }, { region: "Port Noarlunga South 5167" }, { region: "5000" }, { pharmacy: "" }, { pharmacy: "Chemist on Prospect Rd" },
      { pharmacy: "Chemist Warehouse Mt Barker" }, { pharmacy: "TerryWhite Chemmart Norwood" }, { region: "Mount Gambier SA 5290" }]) {
    const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, ...change }), env: env() });
    assert.deepEqual(await r.json(), { ok: true, published: true, verified: false }, JSON.stringify(change));
  }
});
test("sightings: every medicine and brand on the site is known to the check", async () => {
  const { knownMedicine } = await import("../functions/_lib/sighting_check.js");
  const { medicines } = JSON.parse((await import("node:fs")).readFileSync(new URL("../content/medicines.json", import.meta.url), "utf8"));
  for (const m of medicines) for (const n of [m.name, ...(m.brands || [])]) assert.ok(knownMedicine(n), n);
});
test("sightings: only JSON is accepted", async () => {
  // the second one is a type another website could send without the browser asking this site first
  for (const type of ["application/x-www-form-urlencoded", "text/plain; x=application/json", "text/plain"]) {
    const r = await reports.onRequestPost({ request: post("/api/reports", JSON.stringify(sighting), { type }), env: env() });
    assert.equal(r.status, 415, type);
  }
});

test("sightings: the honeypot stores nothing", async () => {
  const e = env();
  const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, website: "spam.example" }), env: e });
  assert.equal(r.status, 200);
  assert.equal(e.DB.raw.prepare("SELECT COUNT(*) AS n FROM sightings").get().n, 0);
});

test("sightings: unknown status, missing fields and contact details are refused", async () => {
  for (const [bad, code] of [[{ status: "maybe" }, 400], [{ region: "" }, 400], [{ note: "ring me on 0412345678" }, 400],
                             [{ note: "email me@example.com" }, 400], [{ pharmacy: "see https://example.com" }, 400]]) {
    const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, ...bad }), env: env() });
    assert.equal(r.status, code, JSON.stringify(bad));
  }
});

test("sightings: a failed spam check is refused and nothing is stored", async () => {
  const e = env();
  const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, token: "bad" }), env: e });
  assert.equal(r.status, 403);
  assert.equal(e.DB.raw.prepare("SELECT COUNT(*) AS n FROM sightings").get().n, 0);
});

test("sightings: a note about prices is dropped, the report is kept", async () => {
  const e = env();
  const r = await reports.onRequestPost({ request: post("/api/reports", { ...sighting, note: "only $20 today" }), env: e });
  assert.equal((await r.json()).noteRemoved, true);
  assert.equal(e.DB.raw.prepare("SELECT note FROM sightings").get().note, "");
});

test("sightings: one visitor is slowed down after 5 reports in 10 minutes", async () => {
  const e = env(), ip = "198.51.100.77";
  const codes = [];
  for (let i = 0; i < 6; i++) codes.push((await reports.onRequestPost({ request: post("/api/reports", sighting, { ip }), env: e })).status);
  assert.deepEqual(codes, [200, 200, 200, 200, 200, 429]);
});

test("sightings list: in stock and low stock for 7 days, none available for 14, held ones never", async () => {
  const e = env();
  const add = (status, days, published = 1, medicine = status + "-" + days) =>
    e.DB.raw.prepare("INSERT INTO sightings (created, medicine, pharmacy, region, status, note, published) VALUES (?, ?, '', 'Norwood', ?, '', ?)")
      .run(daysAgo(days), medicine, status, published);
  add("in_stock", 3); add("in_stock", 9); add("limited_qty", 6); add("limited_qty", 8);
  add("out_of_stock", 9); add("out_of_stock", 15); add("in_stock", 1, 0, "held");
  const j = await (await reports.onRequestGet({ env: e })).json();
  assert.deepEqual(j.reports.map((r) => r.medicine), ["in_stock-3", "limited_qty-6", "out_of_stock-9"]);
  for (const r of j.reports) { assert.equal(r.verified, false); assert.equal(r.label, "Unverified"); }
  assert.ok(!("id" in j.reports[0]), "row ids are not public");
});

// ---------- feedback (/api/feedback) ----------
const fb = { topic: "wrong", message: "The patch page has a typo.", email: "", page: "/using/patches", token: "good" };

test("feedback: a safety concern keeps its topic", async () => {
  const e = env();
  const r = await feedback.onRequestPost({ request: post("/api/feedback", { ...fb, topic: "safety" }), env: e });
  assert.equal(r.status, 200);
  assert.equal(e.DB.raw.prepare("SELECT topic FROM feedback").get().topic, "safety");
});

test("feedback: an unknown topic is filed as other", async () => {
  const e = env();
  await feedback.onRequestPost({ request: post("/api/feedback", { ...fb, topic: "<script>" }), env: e });
  assert.equal(e.DB.raw.prepare("SELECT topic FROM feedback").get().topic, "other");
});

test("feedback: too short, a bad email and a failed spam check are refused", async () => {
  for (const [bad, code] of [[{ message: "hi" }, 400], [{ email: "not-an-email" }, 400], [{ token: "bad" }, 403]]) {
    const e = env();
    const r = await feedback.onRequestPost({ request: post("/api/feedback", { ...fb, ...bad }), env: e });
    assert.equal(r.status, code, JSON.stringify(bad));
    assert.equal(e.DB.raw.prepare("SELECT COUNT(*) AS n FROM feedback").get().n, 0);
  }
});

test("feedback: nothing can be read back through the public address", async () => {
  assert.equal((await feedback.onRequestGet()).status, 404);
});

// ---------- pharmacist stock reports (/api/pharmacy) ----------
const pr = { ahpra: "PHA0001234567", name: "A Pharmacist", pharmacy: "Corner Pharmacy", suburb: "Norwood",
             medicine: "Estradiol patches", status: "in_stock", email: "", note: "", token: "good" };

test("pharmacist: a badly formed registration number is refused", async () => {
  const r = await pharmacy.onRequestPost({ request: post("/api/pharmacy", { ...pr, ahpra: "PHA123" }), env: env() });
  assert.equal(r.status, 400);
});

test("pharmacist: the first report waits for the register check and is not public", async () => {
  const e = env();
  const j = await (await pharmacy.onRequestPost({ request: post("/api/pharmacy", pr), env: e })).json();
  assert.deepEqual(j, { ok: true, published: false, held: "new" });
  const list = await (await pharmacy.onRequestGet({ env: e })).json();
  assert.equal(list.reports.length, 0);
});

test("pharmacist: an approved number without its report key is held", async () => {
  const e = env();
  e.DB.raw.prepare("INSERT INTO pharmacists (ahpra, name, state, created, key_hash) VALUES (?, 'A', 'approved', ?, ?)")
    .run(pr.ahpra, daysAgo(30), "0".repeat(64));
  const j = await (await pharmacy.onRequestPost({ request: post("/api/pharmacy", { ...pr, key: "WRONG-KEY00-00000-00000" }), env: e })).json();
  assert.deepEqual(j, { ok: true, published: false, held: "key" });
});

test("pharmacist: the public list never shows the registration number, name or email", async () => {
  const e = env();
  e.DB.raw.prepare("INSERT INTO pharmacy_reports (created, ahpra, pharmacy, suburb, medicine, status, note, published) VALUES (?, ?, 'P', 'S', 'M', 'in_stock', NULL, 1)")
    .run(daysAgo(1), pr.ahpra);
  const text = await (await pharmacy.onRequestGet({ env: e })).text();
  assert.ok(!text.includes(pr.ahpra));
  assert.deepEqual(Object.keys(JSON.parse(text).reports[0]).sort(), ["created", "medicine", "note", "pharmacy", "status", "suburb"]);
});

// ---------- the robots' entrance (/api/admin) ----------
const robot = (e, query, body, token = TOKEN) => {
  const request = new Request("https://gamsa.au/api/admin" + (query ? "?" + query : ""), { method: body ? "POST" : "GET",
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json", "CF-Connecting-IP": "192.0.2." + (++ipN % 250) },
    body: body ? JSON.stringify(body) : undefined });
  return (body ? admin.onRequestPost : admin.onRequestGet)({ request, env: e });
};
function filled() {
  const e = env(), q = e.DB.raw;
  q.prepare("INSERT INTO feedback (created, topic, page, message, email) VALUES (?, 'other', '/supply', 'SECRET-MESSAGE', 'secret@example.com')").run(daysAgo(1));
  q.prepare("INSERT INTO pharmacists (ahpra, name, email, state, created) VALUES (?, 'SECRET-NAME', 'secret@example.com', 'pending', ?)").run(pr.ahpra, daysAgo(1));
  q.prepare("INSERT INTO pharmacy_reports (created, ahpra, pharmacy, suburb, medicine, status, note, published) VALUES (?, ?, 'SECRET-SHOP', 'S', 'M', 'in_stock', 'SECRET-NOTE', 0)").run(daysAgo(1), pr.ahpra);
  q.prepare("INSERT INTO sightings (created, medicine, pharmacy, region, status, note, published) VALUES (?, 'M', 'SECRET-SHOP', 'R', 'in_stock', 'SECRET-NOTE', 0)").run(daysAgo(1));
  for (const kind of ["enquiry", "alert"]) q.prepare("INSERT INTO mail (received, kind, to_addr, from_addr, from_name, subject, body) VALUES (?, ?, 't@gamsa.au', ?, 'N', ?, ?)")
    .run(daysAgo(1), kind, kind === "alert" ? "alerts@tga.gov.au" : "secret@example.com", kind === "alert" ? "TGA update" : "SECRET-SUBJECT", kind === "alert" ? "Estradiol" : "SECRET-BODY");
  return e;
}

test("robots: no token, a wrong token and a token in the link are refused", async () => {
  const e = env();
  assert.equal((await robot(e, "list=summary", null, "wrong-token-of-at-least-24-chars")).status, 401);
  const r = await admin.onRequestGet({ request: new Request("https://gamsa.au/api/admin?list=summary&token=" + TOKEN), env: e });
  assert.equal(r.status, 401);
  assert.equal((await robot({ ...e, ADMIN_TOKEN: "short" }, "list=summary", null, "short")).status, 401);
});

test("robots: lists carry numbers, dates and states, never a name, message, email, shop or registration number", async () => {
  const e = filled();
  for (const list of ["summary", "feedback&new=1", "pharmacists", "sightings", "mail", "mail&kind=enquiry&new=1"]) {
    const r = await robot(e, "list=" + list), text = await r.text();
    assert.equal(r.status, 200, list);
    assert.ok(!/SECRET|secret@/.test(text) && !text.includes(pr.ahpra), list + ": " + text);
  }
  const p = (await (await robot(e, "list=pharmacists")).json()).pending;
  assert.match(p[0].tag, /^[0-9a-f]{16}$/);
  const alert = (await (await robot(e, "list=mail&kind=alert")).json()).mail[0];
  assert.equal(alert.subject, "TGA update");   // public newsletters keep their text for the weekly update check
  assert.equal((await robot(e, "list=csp")).status, 200);
});

test("robots: can mark things as reported and tidy, but not approve, publish or delete", async () => {
  const e = filled();
  for (const b of [{ action: "approve", ahpra: pr.ahpra }, { action: "publish", kind: "sighting", id: 1 }, { action: "delete", kind: "feedback", id: 1 },
                   { action: "block", ahpra: pr.ahpra }, { action: "newkey", ahpra: pr.ahpra }, { action: "done", kind: "mail", id: 1 }])
    assert.equal((await robot(e, "", b)).status, 400, b.action);
  assert.equal(count(e, "pharmacists WHERE state = 'pending'"), 1);
  assert.equal((await (await robot(e, "", { action: "ack", ids: [1] })).json()).acked, 1);
  assert.equal(count(e, "feedback WHERE notified = 1"), 1);
});

test("tidy: a dry run counts, a real run removes only what is older than 12 months", async () => {
  const e = filled(), q = e.DB.raw;
  q.prepare("INSERT INTO feedback (created, topic, message) VALUES (?, 'other', 'old')").run(daysAgo(400));
  q.prepare("INSERT INTO pharmacists (ahpra, name, email, state, created) VALUES ('PHA0000000009', 'Old', 'o@example.com', 'blocked', ?)").run(daysAgo(400));
  const dry = await (await robot(e, "", { action: "tidy", dry: true })).json();
  assert.equal(dry.counts.feedback, 1);
  assert.equal(count(e, "feedback"), 2);
  await robot(e, "", { action: "tidy", dry: false });
  assert.equal(count(e, "feedback"), 1);
  const b = q.prepare("SELECT name, email, state FROM pharmacists WHERE ahpra = 'PHA0000000009'").get();
  assert.deepEqual({ ...b }, { name: "", email: null, state: "blocked" });   // the block stays, the person's details go
});

test("approve: publishes the pharmacist's reports and gives a key that works once hashed", async () => {
  const e = filled();
  const j = await (await reviewPost(e, { action: "approve", ahpra: pr.ahpra })).json();
  assert.match(j.key, /^[2-9A-Z]{5}(-[2-9A-Z]{5}){3}$/);
  assert.equal(j.published, 1);
  assert.ok(!JSON.stringify(e.DB.raw.prepare("SELECT * FROM pharmacists").all()).includes(j.key.replace(/-/g, "")));
  const r = await (await pharmacy.onRequestPost({ request: post("/api/pharmacy", { ...pr, key: j.key }), env: e })).json();
  assert.equal(r.published, true);
});

// ---------- the door to /admin ----------
const door = (url, init, e = {}) => {
  let let_in = false;
  const context = { request: new Request(url, init), env: e, waitUntil() {}, next: async () => { let_in = true; return new Response("inside"); } };
  return adminDoor(context).then((r) => ({ r, let_in }));
};
test("admin: nobody gets in without a Cloudflare Access login, with or without the admin key", async () => {
  for (const [url, headers, code] of [["https://gamsa.au/admin", {}, 403], ["https://gamsa.au/admin/api/review?list=feedback", {}, 401],
      ["https://gamsa.au/admin/api/review?list=feedback", { Authorization: "Bearer " + TOKEN }, 401],
      ["https://gamsa.au/admin", { "Cf-Access-Jwt-Assertion": "a.b.c" }, 403], ["https://gamsa.pages.dev/admin", {}, 302]]) {
    const { r, let_in } = await door(url, { headers }, { ADMIN_TOKEN: TOKEN });
    assert.equal(r.status, code, url);
    assert.equal(let_in, false, url);
  }
});
test("admin: a change sent from another website is refused before anything else", async () => {
  const body = JSON.stringify({ action: "approve", ahpra: pr.ahpra });
  for (const headers of [{ Origin: "https://evil.example" }, { "Sec-Fetch-Site": "cross-site" }, { Origin: "null" }]) {
    const { r, let_in } = await door("https://gamsa.au/admin/api/review", { method: "POST", headers, body });
    assert.equal(r.status, 403);
    assert.equal(let_in, false);
  }
});
test("admin: a signed login for this team and application gets in; a changed, expired or other one does not", async () => {
  const { verifyAccessToken, ACCESS_TEAM, ACCESS_AUD } = await import("../functions/_lib/access.js");
  const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
  const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "k1" };
  const old = globalThis.fetch;
  globalThis.fetch = async (u) => { assert.equal(String(u), ACCESS_TEAM + "/cdn-cgi/access/certs"); return Response.json({ keys: [jwk] }); };
  try {
    const b64 = (x) => Buffer.from(typeof x === "string" ? x : JSON.stringify(x)).toString("base64url"), now = Math.floor(Date.now() / 1000);
    const make = async (claims, head = { alg: "RS256", kid: "k1" }) => {
      const text = b64(head) + "." + b64({ iss: ACCESS_TEAM, aud: [ACCESS_AUD], exp: now + 600, email: "a@example.com", ...claims });
      return text + "." + Buffer.from(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(text))).toString("base64url");
    };
    const cfg = { team: ACCESS_TEAM, aud: ACCESS_AUD }, good = await make({});
    assert.equal((await verifyAccessToken(good, cfg)).email, "a@example.com");
    const [h, , sig] = good.split(".");
    for (const bad of [await make({ exp: now - 600 }), await make({ aud: ["other"] }), await make({ iss: "https://other.cloudflareaccess.com" }),
                       await make({ nbf: now + 600 }), await make({}, { alg: "none", kid: "k1" }), await make({}, { alg: "RS256", kid: "other" }),
                       h + "." + b64({ iss: ACCESS_TEAM, aud: [ACCESS_AUD], exp: now + 600, email: "evil@example.com" }) + "." + sig, "a.b", ""])
      assert.equal(await verifyAccessToken(bad, cfg), null);
  } finally { globalThis.fetch = old; }
});

// ---------- blocked-content reports ----------
test("csp reports: one noisy day stops at its limit, and the next day still records", async () => {
  const e = env(), send = (page) => csp.onRequestPost({ request: post("/api/csp-report", { "csp-report": { "blocked-uri": "https://x.example", "effective-directive": "img-src", "document-uri": "https://gamsa.au" + page + "?q=private" } }), env: e });
  const add = e.DB.raw.prepare("INSERT INTO csp_reports (day, directive, blocked, page, mode, last) VALUES (?, 'd', 'b', ?, 'enforced', '')");
  for (let i = 0; i < 200; i++) add.run(daysAgo(1).slice(0, 10), "/old" + i);
  await send("/a");
  assert.equal(count(e, "csp_reports WHERE page = '/a'"), 1);
  for (let i = 0; i < 199; i++) add.run(new Date().toISOString().slice(0, 10), "/new" + i);
  await send("/b"); await send("/a");
  assert.equal(count(e, "csp_reports WHERE page = '/b'"), 0);
  assert.equal(e.DB.raw.prepare("SELECT count FROM csp_reports WHERE page = '/a'").get().count, 2);
});

// ---------- the list of tables ----------
test("schema.sql and the statements in the code make the same tables", async () => {
  const cols = (db, t) => db.prepare(`SELECT name, type, "notnull" AS n, pk FROM pragma_table_info('${t}')`).all().map((r) => ({ ...r }));
  const a = d1().raw;
  const fresh = new DatabaseSync(":memory:");
  const E = { DB: { prepare: (sql) => ({ run: async () => fresh.exec(sql) }), batch: (l) => Promise.all(l.map((s) => s.run())) } };
  for (const sql of [MAIL_TABLE, SIGNINS, WATCH]) fresh.exec(sql);
  await ensureHubSchema(E);
  for (const t of ["mail", "admin_signins", "helper_watch", "hub_docs", "hub_log"]) assert.deepEqual(cols(a, t), cols(fresh, t), t);
});

// ---------- visits and downloads (/admin/traffic and the phone widget) ----------
async function get(e, ua, headers = {}, path = "/allies/pharmacy-visit-checklist.pdf") {
  const wait = [];
  const res = await download({ request: new Request("https://gamsa.au" + path, { headers: { "User-Agent": ua, ...headers } }), env: e,
    next: async () => new Response("%PDF"), waitUntil: (p) => wait.push(p) });
  await Promise.all(wait);
  return res;
}
const CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36";
const SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Mobile/15E148 Safari/604.1";

const NAV = { "Sec-Fetch-Mode": "navigate" }, PRESSED = { ...NAV, "Sec-Fetch-Site": "same-origin" }, OUTSIDE = { ...NAV, "Sec-Fetch-Site": "none" };
const PDF = "/allies/pharmacy-visit-checklist.pdf", MARKED = PDF + "?press=1";

test("downloads: a press on the site is a download, a file opened from elsewhere is direct, a robot is neither", async () => {
  const e = env(), n = () => Object.fromEntries(e.DB.raw.prepare("SELECT kind, SUM(n) AS n FROM counts GROUP BY kind").all().map((r) => [r.kind, r.n]));
  await get(e, CHROME, PRESSED, MARKED); assert.deepEqual(n(), { file: 1 });
  await get(e, SAFARI, { Referer: "https://gamsa.au/allies" }, MARKED); assert.deepEqual(n(), { file: 2 });   // older Safari sends no Sec-Fetch headers
  await get(e, CHROME, OUTSIDE); await get(e, CHROME, { ...NAV, "Sec-Fetch-Site": "cross-site" }); await get(e, SAFARI);
  await get(e, CHROME, OUTSIDE, MARKED);                            // a marked address that was copied and shared
  assert.deepEqual(n(), { direct: 4, file: 2 });
  assert.equal(e.DB.raw.prepare("SELECT DISTINCT key FROM counts").get().key, PDF);   // the mark is not stored
  assert.equal(e.DB.raw.prepare("SELECT day FROM counts").get().day, adelaideDay());
  for (const [ua, h, path] of [
    [CHROME, {}, MARKED],                                           // a script using Chrome's name
    [CHROME, PRESSED, PDF],                                         // pressed by a script, so without the mark
    [CHROME, { "Sec-Fetch-Mode": "cors", "Sec-Fetch-Site": "same-origin" }, PDF],
    [CHROME, { "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Site": "cross-site" }, PDF],
    [SAFARI, {}, MARKED],                                           // a phone's download manager asking a second time
    [CHROME, PRESSED, MARKED + "&own=1"],
    ["Mozilla/5.0 (compatible; bingbot/2.0)", PRESSED, MARKED],
    ["Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) Version/13.0.3 Mobile/15E148 Safari/604.1", {}, PDF], ["", {}, PDF]]) {
    const res = await get(e, ua, h, path);
    assert.equal(await res.text(), "%PDF");                         // everyone still gets the file
    assert.deepEqual(n(), { direct: 4, file: 2 }, ua + JSON.stringify(h) + path);
  }
});

test("robots: hosting companies are left out, iCloud Private Relay and home networks are not", () => {
  const from = (asn) => isRobot(Object.assign(new Request("https://gamsa.au/", { headers: { "User-Agent": CHROME, ...NAV } }), { cf: { asn } }));
  for (const asn of [16509, 396982, 132203, 24940]) assert.equal(from(asn), true, String(asn));
  for (const asn of [1221, 4804, 13335, 36183, 54113, undefined]) assert.equal(from(asn), false, String(asn));
});

test("outreach links: only a page of this site can count one", async () => {
  const e = env(), wait = [], send = (h) => ref.onRequestPost({ env: e, waitUntil: (p) => wait.push(p),
    request: new Request("https://gamsa.au/api/ref", { method: "POST", body: "clinic-email", headers: { "User-Agent": CHROME, ...h } }) });
  await send({ "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Site": "same-origin" });
  await send({ "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Site": "cross-site" }); await send({});
  await Promise.all(wait);
  assert.deepEqual({ ...e.DB.raw.prepare("SELECT kind, key, n FROM counts").get() }, { kind: "ref", key: "clinic-email", n: 1 });
});

test("days are Adelaide days", () => {
  assert.equal(adelaideDay(Date.parse("2026-12-27T13:29:00Z")), "2026-12-27");
  assert.equal(adelaideDay(Date.parse("2026-12-27T13:31:00Z")), "2026-12-28");
  assert.equal(dayBack(1, Date.parse("2027-01-01T00:00:00Z")), "2026-12-31");
});

test("traffic: the admin page gets everything, the public widget address only daily totals and files", async () => {
  const e = env(), day = adelaideDay(), put = e.DB.raw.prepare("INSERT INTO traffic VALUES (?, ?, ?, ?, ?, 0)");
  put.run(day, "total", "", 9, 5); put.run(day, "page", "/doses", 4, 2); put.run(day, "from", "www.example.org", 5, 5);
  put.run(dayBack(20), "total", "", 7, 7);
  const c = e.DB.raw.prepare("INSERT INTO counts VALUES (?, ?, ?, ?)");
  c.run(day, "file", "/guides/log-implant.pdf", 2); c.run(day, "ref", "secret-friend", 1); c.run(day, "direct", "/guides/log-implant.pdf", 5);
  const a = await (await traffic.onRequestGet({ env: e })).json();
  assert.deepEqual(a.days, [[dayBack(20), 7, 7, 0], [day, 9, 5, 0]]);
  assert.deepEqual(a.detail, [[day, "from", "www.example.org", 5, 5], [day, "page", "/doses", 4, 2]]);
  assert.deepEqual(a.links, [[day, "secret-friend", 1]]);
  assert.deepEqual([a.files, a.direct], [[[day, "/guides/log-implant.pdf", 2]], [[day, "/guides/log-implant.pdf", 5]]]);
  const res = await pulse.onRequestGet({ env: e }), text = await res.text(), w = JSON.parse(text);
  assert.equal(w.days.length, 14);
  assert.deepEqual(w.days[13], { day, visits: 5, views: 9, downloads: 2 });
  assert.equal(w.days[0].visits, null);                             // a day with no saved figures is not a zero
  assert.deepEqual(w.files, [{ day, name: "Log implant", n: 2 }]);
  assert.doesNotMatch(text, /secret-friend|example\.org|\/doses/);
});
