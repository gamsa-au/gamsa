// Tests for what the robots tell people (.github/scripts): run with  node --test tools/test_robots.mjs
// GitHub is played by a small stand-in that keeps a list of issues and a log of what was done. No network.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const require = createRequire(import.meta.url), here = path.resolve(import.meta.dirname, "..");
const makeIssues = require("../.github/scripts/issues.cjs"), refresh = require("../.github/scripts/refresh.cjs"), failures = require("../.github/scripts/failures.cjs");
const context = {repo: {owner: "o", repo: "r"}, serverUrl: "https://github.com", runId: 7};
const DAY = 864e5, ago = (days) => new Date(Date.now() - days * DAY).toISOString();

function github(seed = [], broken = "") {
  const list = seed.map((i, k) => ({number: k + 1, state: "open", body: "", html_url: `https://x/${k + 1}`, updated_at: ago(1), ...i})), log = [];
  const issues = {
    listForRepo: async ({labels}) => { if (labels === broken) throw new Error("GitHub said no"); return {data: list.filter((i) => i.state === "open" && i.labels.includes(labels))}; },
    listComments: async () => ({data: [{body: "a comment"}]}),
    create: async ({labels, title, body}) => { log.push(`open ${labels[0]}: ${title}`); list.push({number: list.length + 1, state: "open", labels, title, body}); },
    createComment: async ({issue_number, body}) => { log.push(`comment ${issue_number}: ${body}`); },
    update: async ({issue_number, state, body}) => { log.push(state ? `${state} ${issue_number}` : `edit ${issue_number}: ${body}`); Object.assign(list[issue_number - 1], state ? {state} : {body}); }};
  return {api: {rest: {issues}}, list, log};
}
const core = () => ({out: {}, failed: "", setOutput(k, v) { this.out[k] = v; }, setFailed(m) { this.failed = m; }, info() {}, warning() {}});
const write = (files) => { for (const [f, text] of Object.entries(files)) fs.writeFileSync("/tmp/" + f, text); };
const ok = {supply: {outcome: "success", outputs: {}}, check: {outcome: "success", outputs: {}}, build: {outcome: "success", outputs: {}}};
async function tell(steps, seed, job = "success", broken = "") {
  const g = github(seed, broken), c = core();
  await refresh.tell({github: g.api, context, core: c, steps: {...ok, ...steps}, job});
  return {...g, core: c};
}

test("one issue per label: opened, then commented on, then closed", async () => {
  const g = github(), issues = makeIssues({github: g.api, context});
  await issues.found("links", "T", "first"); await issues.found("links", "T", "second"); await issues.found("links", "T", "third", {quiet: true});
  await issues.fixed("links", "fine"); await issues.fixed("links", "fine");
  assert.deepEqual(g.log, ["open links: T", "comment 1: second", "comment 1: fine", "closed 1"]);
  assert.equal(issues.run, "https://github.com/o/r/actions/runs/7");
});

test("a quiet day says nothing", async () => {
  const r = await tell({costs: {outcome: "skipped", outputs: {}}, inbox: {outcome: "success", outputs: {}}});
  assert.deepEqual(r.log, []); assert.deepEqual(r.core.out, {}); assert.equal(r.core.failed, "");
});

test("the data issue names what failed and closes only when that part has worked again", async () => {
  fs.rmSync("/tmp/refresh-why.txt", {force: true});
  const bad = await tell({supply: {outcome: "failure", outputs: {}}, costs: {outcome: "failure", outputs: {}}}, [], "success");
  assert.match(bad.log[0], /^open scraper: Needs a look: Data refresh failed/); assert.match(bad.list[0].body, /medicine supply \(TGA\), PBS amounts.*<!-- steps: supply, costs -->$/s);
  const issue = {labels: ["scraper"], body: bad.list[0].body};
  const half = await tell({costs: {outcome: "skipped", outputs: {}}}, [issue]);   // the next daily run: supply fine, costs not tried
  assert.match(half.log[0], /^edit 1: .*Still failing: PBS amounts\.\n\n<!-- steps: costs -->$/s);
  const all = await tell({costs: {outcome: "success", outputs: {}}}, [{...issue, body: half.list[0].body}]);
  assert.deepEqual(all.log, ["comment 1: Data refreshed successfully again. Closing.", "closed 1"]);
});

test("feedback counts as reported only once its issue exists", async () => {
  write({"inbox.md": "1 feedback", "inbox-title.txt": "New feedback\n"});
  const inbox = {outcome: "success", outputs: {new: "true"}};
  const good = await tell({inbox}); assert.deepEqual(good.log, ["open inbox: Needs a look: New feedback"]); assert.equal(good.core.out.inbox, "true");
  const again = await tell({inbox}, [{labels: ["inbox"]}]); assert.deepEqual(again.log, ["comment 1: **New feedback**\n\n1 feedback"]);
  const down = await tell({inbox}, [], "success", "inbox"); assert.equal(down.core.out.inbox, undefined); assert.match(down.core.failed, /inbox: GitHub said no/);
});

test("one part that breaks does not stop the others", async () => {
  write({"links.md": "one link", "watch.md": "news", "watch-title.txt": "CLINICAL UPDATE: TGA"});
  const r = await tell({links: {outcome: "success", outputs: {broken: "true"}}, watch: {outcome: "success", outputs: {new: "true"}}}, [], "success", "links");
  assert.deepEqual(r.log, ["open watch: Needs a look: CLINICAL UPDATE: TGA"]); assert.equal(r.core.out.watch, "true"); assert.match(r.core.failed, /links/);
});

test("the check-by-hand reminder repeats after four quiet weeks, not before", async () => {
  write({"watch-hand.md": "NHMRC"});
  const watch = {outcome: "success", outputs: {hand: "true"}};
  assert.deepEqual((await tell({watch}, [{labels: ["watchhand"], updated_at: ago(27)}])).log, []);
  assert.deepEqual((await tell({watch}, [{labels: ["watchhand"], updated_at: ago(29)}])).log, ["comment 1: Monthly reminder.\n\nNHMRC"]);
});

test("only a new co-payment asks for the printable; other PBS amounts do not", async () => {
  const costs = {outcome: "success", outputs: {changed: "true"}};
  write({"costs.log": "Updated: safety_net: 1 -> 2"}); assert.deepEqual((await tell({costs})).log, []);
  write({"costs.log": "Updated: general_copay: 25 -> 26"}); assert.match((await tell({costs})).log[0], /New PBS co-payment/);
});

test("the run status keeps a monthly part that failed before and was not tried again", async () => {
  const from = process.cwd(), dir = fs.mkdtempSync(path.join(os.tmpdir(), "gamsa-")); process.chdir(dir);
  try {
    write({"refresh-why.txt": "The TGA could not be reached."});
    const steps = {...ok, supply: {outcome: "failure", outputs: {}}, costs: {outcome: "skipped", outputs: {}}, again: {outcome: "success", outputs: {failed: "costs"}}};
    await refresh.status({github: github([{labels: ["scraper"]}]).api, context, core: core(), steps});
    const {finishedAt, ...s} = JSON.parse(fs.readFileSync("data/status.json", "utf8"));
    assert.match(finishedAt, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);   // the Cloudflare watchdog reads this
    assert.deepEqual(s, {ok: false, failedSteps: ["supply", "costs"], issue: "https://x/1", monthlyCostsRun: false, linksBroken: false, supplyWhy: "tga-down"});
  } finally { process.chdir(from); fs.rmSync(dir, {recursive: true}); fs.rmSync("/tmp/refresh-why.txt", {force: true}); }
});

test("a failed robot stops counting once it has worked, been changed or been removed", async () => {
  const run = (id, name) => ({workflow_id: id, name, path: name + ".yml", created_at: ago(2), status: "failure"});
  const runs = [run(1, "worked since"), run(2, "changed since"), run(3, "still failing"), run(4, "removed"), {...run(3, "too old"), created_at: ago(9)}, run(5, "Weekly digest"),
    {...run(6, "check on a pull request"), event: "pull_request"}, {...run(7, "test run on a branch"), head_branch: "claude/x"}];
  const api = {paginate: async (_, {status}) => runs.filter((x) => x.status === status), rest: {
    actions: {listWorkflowRuns: async ({workflow_id: id}) => { if (id === 4) throw Object.assign(new Error("gone"), {status: 404}); return {data: {workflow_runs: [{conclusion: id === 1 ? "success" : "failure"}]}}; }},
    repos: {listCommits: async ({path: p}) => ({data: p.startsWith("changed") ? [{}] : []})}}};
  const {sure, still, recovered} = await failures({github: api, context, core: core()}, new Date(Date.now() - 7 * DAY), new Date());
  assert.ok(sure); assert.deepEqual(still.map((x) => x.name), ["still failing"]); assert.deepEqual(recovered.map((x) => x.name), ["worked since", "changed since", "removed"]);
});

test("nothing that runs by itself uses AI", () => {
  const bad = [], ai = /api\.(anthropic|openai|mistral|cohere|deepseek|groq)\.|generativelanguage\.googleapis|openrouter\.ai|\bAI\.run\(|anthropics\/claude-code-action|(import|require).{0,20}\b(openai|anthropic)\b/i;
  const look = (dir) => { for (const f of fs.readdirSync(dir, {withFileTypes: true})) {
    const p = path.join(dir, f.name);
    if (f.isDirectory()) { if (!["node_modules", "__pycache__"].includes(f.name)) look(p); }
    else if (/\.(ya?ml|c?m?js|py|toml|txt|json)$/.test(f.name) && f.name !== "test_robots.mjs" && ai.test(fs.readFileSync(p, "utf8"))) bad.push(p);
  } };
  for (const d of [".github", "scraper", "workers", "functions", "tools", "sitegen", "src"]) look(path.join(here, d));
  assert.deepEqual(bad, []);
});
