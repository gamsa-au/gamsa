// npm test   (run from workers/helper)
import test from "node:test";
import assert from "node:assert/strict";
import { signinAlerts, signinEmail, adelaide, FROM } from "../src/signins.js";

class FakeEmail { constructor(from, to, raw) { Object.assign(this, { from, to, raw }); } }

function fakeDb(rows, { missing = false } = {}) {
  const marks = [];
  return {
    marks,
    prepare(sql) {
      return {
        bind: (...a) => ({ run: async () => { marks.push(a); } }),
        all: async () => { if (missing) throw new Error("D1_ERROR: no such table: admin_signins"); return { results: rows }; },
      };
    },
  };
}

const row = { id: 7, email: "ted@example.com", iat: 1797150000, at: "2026-12-14T09:00:00Z", country: "AU", city: "Adelaide",
  ip: "203.0.113.5", agent: "Mozilla/5.0\r\nBcc: evil@example.com" };

test("emails new sign-ins before the end date and marks them sent", async () => {
  const sent = [], DB = fakeDb([row]);
  const env = { DB, FORWARD_TO: "gamsa@example.com", SIGNIN_ALERTS_UNTIL: "2027-01-12T13:30:00Z",
    SEND_EMAIL: { send: async (m) => { sent.push(m); } } };
  await signinAlerts(env, new Date("2026-12-14T09:05:00Z"), FakeEmail);
  assert.equal(sent.length, 1);
  assert.equal(sent[0].from, FROM);
  assert.equal(sent[0].to, "gamsa@example.com");
  assert.match(sent[0].raw, /^Subject: GAMSA admin sign-in: ted@example\.com\r$/m);
  assert.match(sent[0].raw, /Adelaide, AU/);
  assert.doesNotMatch(sent[0].raw, /^Bcc:/m);           // no header injection from the browser string
  assert.deepEqual(DB.marks, [[1, 7]]);
});

test("after the end date: keeps rows, sends nothing", async () => {
  const sent = [], DB = fakeDb([row]);
  const env = { DB, FORWARD_TO: "g@example.com", SIGNIN_ALERTS_UNTIL: "2027-01-12T13:30:00Z", SEND_EMAIL: { send: async (m) => sent.push(m) } };
  await signinAlerts(env, new Date("2027-01-12T13:31:00Z"), FakeEmail);
  assert.equal(sent.length, 0);
  assert.deepEqual(DB.marks, [[2, 7]]);
});

test("binding not set up yet: leaves rows to retry", async () => {
  const DB = fakeDb([row]);
  await signinAlerts({ DB, SIGNIN_ALERTS_UNTIL: "2027-01-12T13:30:00Z" }, new Date("2026-12-14T09:05:00Z"), FakeEmail);
  assert.deepEqual(DB.marks, []);
});

test("no table yet is not an error", async () => {
  await signinAlerts({ DB: fakeDb([], { missing: true }) }, new Date(), FakeEmail);
});

test("dates read in Adelaide time", () => {
  assert.match(adelaide("2027-01-12T13:30:00Z"), /13 Jan 2027/);
  assert.match(signinEmail(row, "g@example.com", "2027-01-12T13:30:00Z"), /stop by themselves on Wed,? 13 Jan 2027\./);
});

test("SIGNIN_ALERTS_UNTIL = always keeps emailing and says how to stop", async () => {
  const sent = [];
  const env = { DB: fakeDb([row]),
    FORWARD_TO: "g@example.com", SIGNIN_ALERTS_UNTIL: "always", SEND_EMAIL: { send: async (m) => sent.push(m) } };
  await signinAlerts(env, new Date("2030-01-01T00:05:00Z"), FakeEmail);  // years after any date
  assert.equal(sent.length, 1);
  assert.match(signinEmail({ email: "a@example.com", at: "2030-01-01T00:00:00Z" }, "g@example.com", "always"), /To stop these emails/);
});

test("one email that can't be sent does not hold up the next", async () => {
  const sent = [], DB = fakeDb([row, { ...row, id: 8, email: "b@example.com" }]);
  await signinAlerts({ DB, FORWARD_TO: "g@example.com", SIGNIN_ALERTS_UNTIL: "always",
    SEND_EMAIL: { send: async (m) => { if (/ted@/.test(m.raw)) throw new Error("refused"); sent.push(m); } } }, new Date(), FakeEmail);
  assert.equal(sent.length, 1);
  assert.deepEqual(DB.marks, [[1, 8]]);   // the first stays unsent and is tried again
});
