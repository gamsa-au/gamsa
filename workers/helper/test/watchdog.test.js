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
const ago = (h) => new Date(NOW - h * 3.6e6).toISOString();
// runs: the uptime check's runs, newest first, as GitHub lists them. staleSearch: what GitHub answers when asked to
// filter by status (on 24-25 Dec 2026 that answer was days old five times).
function fetcher({ site = "ok", uptimeHoursAgo = 0.2, refreshHoursAgo = 5, runs, staleSearch } = {}) {
  return async (url) => {
    if (url.startsWith("https://gamsa.au/")) {
      if (site === "throw") throw Object.assign(new Error("timeout"), { name: "AbortError" });
      return new Response(site === "ok" ? '<main class="view on">' : "Bad gateway", { status: site === "ok" ? 200 : 502 });
    }
    if (url.includes("/actions/workflows/uptime.yml/runs")) {
      if (staleSearch && /[?&]status=/.test(url)) return Response.json({ workflow_runs: [{ conclusion: "success", updated_at: ago(staleSearch) }] });
      return Response.json({ workflow_runs: runs || [{ conclusion: "success", updated_at: ago(uptimeHoursAgo) }] });
    }
    if (url.includes("/data/status.json"))
      return Response.json({ finishedAt: ago(refreshHoursAgo) });
    throw new Error("unexpected " + url);
  };
}
const env = (DB, sent) => ({ DB, REPO: "gamsa-au/gamsa", GITHUB_TOKEN: "t", FORWARD_TO: "g@example.com",
  SEND_EMAIL: { send: async (m) => sent.push(m) } });

const subjects = (sent) => sent.map((m) => m.raw.match(/Subject: (.*)/)[1].trim());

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

test("refresh stale: one email, straight away", async () => {
  const sent = [], DB = fakeDb();
  await watchdog(env(DB, sent), NOW, FakeEmail, fetcher({ refreshHoursAgo: 40 }));
  assert.deepEqual(subjects(sent), ["Needs a look: the daily data refresh has stopped"]);
});

test("GitHub stopped: one email after the second check, one when it runs again", async () => {
  const sent = [], DB = fakeDb(), e = env(DB, sent);
  for (let i = 0; i < 3; i++) await watchdog(e, NOW, FakeEmail, fetcher({ uptimeHoursAgo: 3 }));
  assert.deepEqual(subjects(sent), ["Needs a look: GitHub's checks have stopped"]);
  await watchdog(e, NOW, FakeEmail, fetcher());
  assert.deepEqual(subjects(sent).slice(1), ["Fixed: GitHub's checks are running again"]);
});

test("one old answer from GitHub, then a good one: no email at all (24-25 Dec 2026)", async () => {
  const sent = [], DB = fakeDb(), e = env(DB, sent);
  await watchdog(e, NOW, FakeEmail, fetcher({ uptimeHoursAgo: 235.7 }));
  await watchdog(e, NOW, FakeEmail, fetcher());
  await watchdog(e, NOW, FakeEmail, fetcher({ uptimeHoursAgo: 27 }));
  assert.equal(sent.length, 0);
});

test("GitHub's search answer is days old but its plain list is fresh: counts as running", async () => {
  const r = await checkGithub(fetcher({ staleSearch: 235.7 }), env(), NOW);
  assert.deepEqual(r, { ok: true, detail: "last good uptime check 0.2 hours ago" });
});

test("a failed or unfinished newest run is passed over for the last good one", async () => {
  const runs = [{ conclusion: null, updated_at: ago(0) }, { conclusion: "failure", updated_at: ago(0.2) }, { conclusion: "success", updated_at: ago(0.5) }];
  assert.deepEqual(await checkGithub(fetcher({ runs }), env(), NOW), { ok: true, detail: "last good uptime check 0.5 hours ago" });
  const bad = await checkGithub(fetcher({ runs: runs.slice(0, 2) }), env(), NOW);
  assert.equal(bad.ok, false, "no good run in the list still counts as stopped");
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
