// npm test   (run from workers/helper)
import test from "node:test";
import assert from "node:assert/strict";
import { watchdog, watchEmail, checkSite, checkGithub } from "../src/watchdog.js";

class FakeEmail { constructor(from, to, raw) { Object.assign(this, { from, to, raw }); } }

function fakeDb() {
  const rows = new Map();
  return {
    rows,
    prepare(sql) {
      const stmt = {
        run: async () => {},
        all: async () => ({ results: [...rows.values()] }),
        bind: (...a) => ({ run: async () => { rows.set(a[0], { name: a[0], fails: a[1], alerted: a[2], detail: a[3] }); } }),
      };
      return stmt;
    },
  };
}

const NOW = new Date("2026-12-22T00:00:00Z");
function fetcher({ site = "ok", uptimeHoursAgo = 0.2, refreshHoursAgo = 5 } = {}) {
  return async (url) => {
    if (url.startsWith("https://gamsa.au/")) {
      if (site === "throw") throw Object.assign(new Error("timeout"), { name: "AbortError" });
      return new Response(site === "ok" ? '<main class="view on">' : "Bad gateway", { status: site === "ok" ? 200 : 502 });
    }
    if (url.includes("/actions/workflows/uptime.yml/runs"))
      return Response.json({ workflow_runs: [{ updated_at: new Date(NOW - uptimeHoursAgo * 3.6e6).toISOString() }] });
    if (url.includes("/data/status.json"))
      return Response.json({ finishedAt: new Date(NOW - refreshHoursAgo * 3.6e6).toISOString() });
    throw new Error("unexpected " + url);
  };
}
const env = (DB, sent) => ({ DB, REPO: "gamsa-au/gamsa", GITHUB_TOKEN: "t", FORWARD_TO: "g@example.com",
  SEND_EMAIL: { send: async (m) => sent.push(m) } });

test("all fine: no email, nothing stored", async () => {
  const sent = [], DB = fakeDb();
  await watchdog(env(DB, sent), NOW, FakeEmail, fetcher());
  assert.equal(sent.length, 0);
  assert.equal(DB.rows.size, 0);
});

test("site down: one email after the second failed check, one when back", async () => {
  const sent = [], DB = fakeDb(), e = env(DB, sent);
  await watchdog(e, NOW, FakeEmail, fetcher({ site: "down" }));
  assert.equal(sent.length, 0, "a single failure sends nothing");
  await watchdog(e, NOW, FakeEmail, fetcher({ site: "throw" }));
  assert.equal(sent.length, 1);
  assert.match(sent[0].raw, /Subject: Needs a look: gamsa\.au is down/);
  await watchdog(e, NOW, FakeEmail, fetcher({ site: "down" }));
  assert.equal(sent.length, 1, "no repeat while it stays down");
  await watchdog(e, NOW, FakeEmail, fetcher());
  assert.equal(sent.length, 2);
  assert.match(sent[1].raw, /Subject: Fixed: gamsa\.au is back up/);
});

test("refresh stale: an email straight away; GitHub stopped: after the second look", async () => {
  const sent = [], DB = fakeDb(), stale = fetcher({ uptimeHoursAgo: 3, refreshHoursAgo: 40 });
  await watchdog(env(DB, sent), NOW, FakeEmail, stale);
  assert.equal(sent.length, 1);
  await watchdog(env(DB, sent), NOW, FakeEmail, stale);
  assert.deepEqual(sent.map((m) => m.raw.match(/Subject: (.*)/)[1]),
    ["Needs a look: the daily data refresh has stopped", "Needs a look: GitHub's checks have stopped"]);
});

test("a page without its content counts as down", async () => {
  const r = await checkSite(async () => new Response("<html>maintenance</html>", { status: 200 }), NOW);
  assert.equal(r.ok, false);
});

test("email headers cannot be broken by odd text", () => {
  const raw = watchEmail("site", false, "x\r\nBcc: evil@example.com", "g@example.com\r\nBcc: x", NOW);
  assert.equal((raw.match(/^Bcc:/gm) || []).length, 0);
});

test("GitHub having trouble answering is not the same as its robots stopping", async () => {
  for (const status of [500, 502, 503, 429]) assert.equal(await checkGithub(async () => new Response("", { status }), { GITHUB_TOKEN: "t", REPO: "r" }, NOW), null);
  assert.equal((await checkGithub(async () => new Response("", { status: 401 }), { GITHUB_TOKEN: "t", REPO: "r" }, NOW)).ok, false);   // the token ran out
});
