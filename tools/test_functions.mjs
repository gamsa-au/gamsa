// Tests for the site's form handlers (functions/api): run with  node --test tools/test_functions.mjs
// Added Dec 2026 after an outside review noted that changes to functions/ never ran any tests.
// Needs Node 22.13 or later (built-in node:sqlite stands in for Cloudflare D1; nothing to install).
// The Turnstile check is faked: the token "good" passes, anything else fails. No network is used.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

import * as reports from "../functions/api/reports.js";
import * as feedback from "../functions/api/feedback.js";
import * as pharmacy from "../functions/api/pharmacy.js";
import * as csp from "../functions/api/csp-report.js";

// ---------- a small D1 stand-in over SQLite ----------
function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("../functions/schema.sql", import.meta.url), "utf8"));
  const prepare = (sql) => {
    let args = [];
    const st = {
      bind: (...a) => { args = a; return st; },
      run: async () => { db.prepare(sql).run(...args); return { success: true }; },
      first: async () => db.prepare(sql).get(...args) ?? null,
      all: async () => ({ results: db.prepare(sql).all(...args) }),
    };
    return st;
  };
  return { prepare, raw: db };
}
const env = () => ({ DB: d1(), TURNSTILE_SECRET: "test-secret" });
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
