// npm test   (run from workers/helper)
import test from "node:test";
import assert from "node:assert/strict";
import { authOf, handleEmail, htmlToText, kindFor } from "../src/mail.js";

const CF = "mx.cloudflare.net; dkim=pass header.d=example.com header.s=s1 header.b=abc; dmarc=fail header.from=example.com policy.dmarc=none; spf=pass (mx.cloudflare.net: domain of a@example.com designates 192.0.2.1 as permitted sender) smtp.mailfrom=a@example.com";

test("sender checks: only Cloudflare's own verdict counts", () => {
  assert.equal(authOf(CF), "spf=pass dkim=pass dmarc=fail");
  assert.equal(authOf(CF + ", mx.cloudflare.net; dmarc=pass; dkim=pass; spf=pass"), "spf=pass dkim=pass dmarc=fail");
  // the sender adds a header with a verdict Cloudflare did not give
  assert.equal(authOf("mx.cloudflare.net; spf=fail, mx.cloudflare.net; dmarc=pass"), "spf=fail dkim=none dmarc=none");
  assert.equal(authOf("mx.google.com; dmarc=pass"), "");
  assert.equal(authOf(null), "");
});

test("addresses and HTML", () => {
  assert.equal(kindFor("Updates@gamsa.au"), "alert");
  assert.equal(kindFor("enquiries@gamsa.au"), "enquiry");
  assert.equal(htmlToText("<style>x</style><p>One</p><p>Two &amp; three</p><script>bad()</script>"), "One\nTwo & three");
});

function message(raw, { to = "enquiries@gamsa.au", fail = false } = {}) {
  const sent = [], bytes = new TextEncoder().encode(raw);
  return { sent, to, from: "a@example.com", rawSize: bytes.length, raw: new Response(bytes).body,
    headers: new Headers({ "authentication-results": CF, subject: "Hello" }),
    forward: async (x) => { if (fail) throw new Error("refused"); sent.push(x); } };
}
function db(today = 0) {
  const rows = [];
  return { rows, prepare: (sql) => ({ run: async () => {}, bind: (...a) => ({ first: async () => ({ n: today }), run: async () => { if (/^INSERT/.test(sql)) rows.push(a); } }) }) };
}
const RAW = "From: A Person <a@example.com>\r\nTo: enquiries@gamsa.au\r\nSubject: Hello\r\nMessage-ID: <1@example.com>\r\nContent-Type: text/plain\r\n\r\nThank you for the site.\r\n";

test("an email is forwarded first, then filed with its text", async () => {
  const m = message(RAW), DB = db();
  await handleEmail(m, { DB, FORWARD_TO: "g@example.com" });
  assert.deepEqual(m.sent, ["g@example.com"]);
  const [, kind, to, from, name, subject, body, , , auth, id, forwarded] = DB.rows[0];
  assert.deepEqual([kind, to, from, name, subject, body.trim(), auth, id, forwarded],
    ["enquiry", "enquiries@gamsa.au", "a@example.com", "A Person", "Hello", "Thank you for the site.", "spf=pass dkim=pass dmarc=fail", "<1@example.com>", 1]);
});

test("a failed forward is still filed, and shows as an error", async () => {
  const DB = db();
  await assert.rejects(handleEmail(message(RAW, { fail: true }), { DB, FORWARD_TO: "g@example.com" }), /refused/);
  assert.equal(DB.rows.length, 1);
  assert.equal(DB.rows[0][11], 0);
});

test("a flood is forwarded but not copied", async () => {
  const m = message(RAW), DB = db(300);
  await handleEmail(m, { DB, FORWARD_TO: "g@example.com" });
  assert.equal(m.sent.length, 1);
  assert.equal(DB.rows.length, 0);
});
