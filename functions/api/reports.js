// Patient sightings (v12; v19 security release). POST — record what a patient saw on a pharmacy shelf
// (Turnstile-checked, honeypot, nothing identifying). GET — public list, newest first: "none available" for 14 days,
// "in stock" and "low stock" for 7 days (Dec 2026 audit: what is on a shelf changes fastest).
// Same D1 binding (DB) and TURNSTILE_SECRET as the other forms. Admin list and delete moved to /api/admin.
import { json, clean, readJson, turnstileOk, tooMany, tableBusy, factsOnly, ensureSchema, edgeCached } from "../_lib/util.js";
import { knownMedicine, knownPharmacy, knownPlace } from "../_lib/sighting_check.js";
//
// Every sighting is marked unverified ("verified": false, "label": "Unverified") in the public list.
// Dec 2026 (full review, item S1): free text never goes live unread. A sighting shows straight away only if it has no
// note, names a medicine or brand the site knows, and every word of the pharmacy and suburb is one the site knows too
// (functions/_lib/sighting_check.js; a phone number or a remark typed there never goes live). Anything else is
// stored with published = 0 and waits for Publish on /admin; the daily inbox issue says how many are waiting.
// One-line switch: set HOLD_FOR_REVIEW to true to hold every new sighting in the same way.
const HOLD_FOR_REVIEW = false;

const DAYS = 14, SEEN_DAYS = 7, MAX = 60;   // SEEN_DAYS: in_stock and limited_qty drop off sooner
const STATUS = new Set(["in_stock", "limited_qty", "out_of_stock"]);

export async function onRequestPost({ request, env }) {
  if (!env.DB || !env.TURNSTILE_SECRET) return json({ ok: false, error: "not-configured" }, 503);
  const { b, res } = await readJson(request);
  if (res) return res;
  if (b.website) return json({ ok: true });
  const medicine = clean(b.medicine, 60), pharmacy = clean(b.pharmacy, 60), region = clean(b.region, 40),
        rawNote = clean(b.note, 140), status = String(b.status || "");
  if (medicine.length < 2 || region.length < 2) return json({ ok: false, error: "field" }, 400);
  if (!STATUS.has(status)) return json({ ok: false, error: "status" }, 400);
  if (/@|https?:\/\/|\bwww\.|\b\d{8,}\b/i.test(medicine + " " + pharmacy + " " + region + " " + rawNote)) return json({ ok: false, error: "personal" }, 400);
  const note = factsOnly(rawNote);
  if (await tooMany(request, "si", 5, 10 * 60e3)) return json({ ok: false, error: "rate" }, 429);
  // sendIp false: sightings are anonymous, so the visitor's IP is not passed on to Turnstile
  if (!(await turnstileOk(request, env, b.token, { sendIp: false }))) return json({ ok: false, error: "verify" }, 403);
  await ensureSchema(env);
  if (await tableBusy(env, "sightings", 40)) return json({ ok: false, error: "rate" }, 429);
  const held = HOLD_FOR_REVIEW ? "review" : note ? "note" : !knownMedicine(medicine) ? "medicine"
             : !(knownPlace(region) && (!pharmacy || knownPharmacy(pharmacy))) ? "place" : "";
  await env.DB.prepare("INSERT INTO sightings (created, medicine, pharmacy, region, status, note, published) VALUES (?, ?, ?, ?, ?, ?, ?)")
    .bind(new Date().toISOString(), medicine, pharmacy, region, status, note, held ? 0 : 1).run();
  const out = { ok: true, published: !held, verified: false };
  if (held) out.held = held;
  if (rawNote && !note) out.noteRemoved = true;
  return json(out);
}

export const onRequestGet = (context) => edgeCached(context, list);

async function list({ env }) {
  if (!env.DB) return json({ reports: [] });
  await ensureSchema(env);
  const since = new Date(Date.now() - DAYS * 864e5).toISOString(), seenSince = new Date(Date.now() - SEEN_DAYS * 864e5).toISOString();
  const { results } = await env.DB.prepare(
    "SELECT created, medicine, pharmacy, region, status, note FROM sightings WHERE published = 1 AND created >= ? " +
    "AND (status = 'out_of_stock' OR created >= ?) ORDER BY created DESC LIMIT ?")
    .bind(since, seenSince, MAX).all();
  return json({ reports: results.map((r) => ({ channel: "patient", medicine: r.medicine, pharmacy: r.pharmacy, region: r.region,
    status: r.status, note: factsOnly(r.note), createdAt: r.created, verified: false, label: "Unverified" })) });
}
