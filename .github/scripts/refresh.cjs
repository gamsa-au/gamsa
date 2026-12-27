// What the daily and monthly data refresh (refresh.yml) tells people, and the run status it writes for the site.
// `steps` is every earlier step of the run: {supply: {outcome: "success", outputs: {held: "true"}}, ...}. The robots
// in scraper/ write the texts to /tmp. Tests: node --test tools/test_robots.mjs
const fs = require("fs");

const read = (file) => fs.readFileSync(file, "utf8");
const maybe = (file) => { try { return read(file); } catch (e) { return ""; } };   // a file that is not always there
const PARTS = {supply: "medicine supply (TGA)", costs: "PBS amounts", premiums: "PBS brand premiums and listings",
  check: "the data check", build: "building the site", other: "another step"};
const asked = (steps) => ({outcome: (id) => (steps[id] || {}).outcome || "", yes: (id, key) => ((steps[id] || {}).outputs || {})[key] === "true"});

// The "scraper" issue names the parts that failed, and closes only when each of those parts has worked again: a monthly
// part (costs, premiums) is not fixed by a daily run that skipped it. What is still failing is kept in a hidden line.
async function dataIssue(issues, steps, job) {
  const {outcome} = asked(steps), parts = Object.keys(PARTS).filter((k) => k !== "other");
  const failed = parts.filter((k) => outcome(k) === "failure"), fine = parts.filter((k) => outcome(k) === "success");
  if (job === "failure" && !failed.length) failed.push("other");
  if (job === "success") fine.push("other");
  const say = (list) => list.map((k) => PARTS[k]).join(", "), mark = (list) => `<!-- steps: ${list.join(", ")} -->`;
  const open = await issues.open("scraper");
  if (!open.length && failed.length) {
    const why = maybe("/tmp/refresh-why.txt").trim();   // the supply robot's own reason: TGA down, or its page changed
    await issues.create("scraper", "Needs a look: Data refresh failed - site figures are going stale",
      `A scheduled refresh failed (${say(failed)}), so the site is serving its last good data. ` +
      (why ? "Medicine supply: " + why : "Usual causes: the TGA or PBS site is down, or changed its page layout.") +
      " The site degrades rather than breaking - nothing is overwritten with bad data. The failed part is tried again every day," +
      ` and this issue closes itself once it has worked.\n\n${issues.run}\n\n${mark(failed)}`);
  }
  for (const issue of open) {
    const text = issue.body || "", was = ((text.match(/<!-- steps: ([a-z, ]*) -->/) || [])[1] || "supply").split(", ").filter(Boolean);
    const left = [...new Set([...was.filter((k) => !fine.includes(k)), ...failed])];
    if (!left.length) await issues.close(issue, "Data refreshed successfully again. Closing.");
    else if (left.join() !== was.join())
      await issues.edit(issue, text.replace(/\n*<!-- steps: [a-z, ]* -->/, "") + `\n\nStill failing: ${say(left)}.\n\n${mark(left)}`);
  }
}

// A shortage that vanishes from the TGA's list may only have been renamed there: the site keeps it for up to 7 days.
async function supplyIssue(issues, {yes}) {
  if (yes("supply", "held")) await issues.found("supply", "Needs a look: A shortage vanished from the TGA's list", read("/tmp/refresh-held.md"),
    {quiet: !yes("supply", "heldnew")});
  else if (yes("supply", "noneheld")) await issues.fixed("supply",
    "Settled: every one is either back on the TGA's list or has been gone for a week, and the site shows that. Closing.");
}

// PBS changes update the site by themselves; a person reads the wording, then closes the issue.
async function pbsIssue(issues, {yes}) {
  if (yes("premiums", "changed")) await issues.found("pbs", "Needs a look: PBS brand premiums or listings changed — check the costs wording",
    "The monthly PBS check found changes. The figures on the site have updated automatically; read the costs page prose and the affected" +
    " medicine pages in case the wording needs a human touch.\n\n```\n" + read("/tmp/premiums.log") + "\n```", {quiet: true});
  // The Safety Net amounts change every January and need nobody. Only the co-payment itself is typed in one printable.
  const log = maybe("/tmp/costs.log").split("\n").filter((l) => l.startsWith("Updated:")).join("\n");
  if (yes("costs", "changed") && /_copay:/.test(log)) await issues.found("pbs", "Needs a look: New PBS co-payment: update the pharmacy visit checklist",
    "The PBS co-payment changed this month. **The website has already updated itself** (gamsa.au/costs and every page that shows it).\n\n" +
    "```\n" + log + "\n```\n\n**One thing to do by hand:** the printable `static/allies/pharmacy-visit-checklist.pdf` has the co-payment" +
    " typed in (\"up to ... a script\"). Run `python3 tools/pharmacy_checklist.py`: it takes the new amounts by itself. See job 16 in the handover guide. Then close this issue.");
}

async function linksIssue(issues, {yes, outcome}) {
  if (yes("links", "broken")) await issues.found("links", "Needs a look: Some outside links on gamsa.au are broken", read("/tmp/links.md"));
  else if (outcome("links") === "success" || yes("relinks", "clear"))
    await issues.fixed("links", "Every outside link that was broken works again (or has been changed). Closing.");
}

// Every find opens a new issue of its own, so none is missed (Ted, 19 Dec 2026). A person closes it once read.
async function clinicalIssue(issues, {yes}, core) {
  if (!yes("watch", "new")) return;
  await issues.create("watch", "Needs a look: " + (maybe("/tmp/watch-title.txt").trim() || "CLINICAL UPDATE: new items to read"), read("/tmp/watch.md"));
  core.setOutput("watch", "true");   // only now are the alert emails marked as reported
}

async function unreadIssue(issues, {yes, outcome}) {
  if (yes("watch", "unread")) await issues.found("watchfail", "Needs a look: Weekly update check could not read some sites", read("/tmp/watch-unread.md"));
  else if (yes("watch", "ran") && outcome("watch") === "success")
    await issues.fixed("watchfail", "The update check has now read every site. Closing.");
}

// A source nobody could read for 21 days is checked by hand. The reminder repeats once the issue has been quiet for
// 28 days, so a person's "checked" comment starts the month again.
async function byHandIssue(issues, {yes}) {
  if (yes("watch", "hand")) {
    const body = read("/tmp/watch-hand.md"), [issue] = await issues.open("watchhand");
    if (!issue) await issues.create("watchhand", "Needs a look: Check these clinical-update sources by hand", body);
    else if (Date.now() - new Date(issue.updated_at).getTime() >= 28 * 864e5) await issues.comment(issue, "Monthly reminder.\n\n" + body);
  }
  if (yes("watch", "handclear")) await issues.fixed("watchhand", "The update check can read every source again. Closing.");
}

async function inboxIssue(issues, {yes}, core) {
  if (yes("inbox", "new")) {
    const body = read("/tmp/inbox.md"), title = read("/tmp/inbox-title.txt").trim();
    await issues.found("inbox", "Needs a look: " + title, body, {again: `**${title}**\n\n${body}`});
    core.setOutput("inbox", "true");   // only now are the feedback and emails marked as reported
  }
  if (yes("inbox", "clear")) await issues.fixed("inbox", "Nothing is waiting in the admin inbox any more. Closing.");
}

// Each part on its own: one that fails does not stop the others, but turns the run red.
exports.tell = async ({github, context, core, steps, job}) => {
  const issues = require("./issues.cjs")({github, context}), ask = asked(steps), broke = [];
  const parts = {data: () => dataIssue(issues, steps, job), supply: () => supplyIssue(issues, ask), pbs: () => pbsIssue(issues, ask),
    links: () => linksIssue(issues, ask), clinical: () => clinicalIssue(issues, ask, core), unread: () => unreadIssue(issues, ask),
    "by hand": () => byHandIssue(issues, ask), inbox: () => inboxIssue(issues, ask, core)};
  for (const [name, part] of Object.entries(parts)) try { await part(); } catch (e) { broke.push(`${name}: ${e.message}`); }
  if (broke.length) core.setFailed("Could not update every issue. " + broke.join("; "));
};

// data/status.json, saved on every run, good or bad. The build reads only supplyWhy from it, so the notice strip can say
// that the TGA's database isn't responding. The hub and the Cloudflare watchdog read the rest.
exports.status = async ({github, context, core, steps}) => {
  const {outcome, yes} = asked(steps), ids = ["supply", "costs", "premiums", "inbox", "check", "build", "links", "watch"];
  const failed = ids.filter((k) => outcome(k) === "failure");
  // a monthly part that failed before and was not tried in this run has still failed
  const before = (((steps.again || {}).outputs || {}).failed || "").split(",").filter((k) => k && !failed.includes(k) && outcome(k) !== "success");
  let issue = null;
  try { issue = ((await require("./issues.cjs")({github, context}).open("scraper"))[0] || {}).html_url || null; }
  catch (e) { core.warning("could not list issues: " + e.message); }
  const down = /could not be reached/.test(maybe("/tmp/refresh-why.txt"));
  const status = {finishedAt: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"), ok: !failed.length, failedSteps: failed.concat(before), issue,
    monthlyCostsRun: outcome("costs") !== "skipped", linksBroken: yes("links", "broken"),
    supplyWhy: outcome("supply") !== "failure" ? null : down ? "tga-down" : "layout"};
  fs.mkdirSync("data", {recursive: true});
  fs.writeFileSync("data/status.json", JSON.stringify(status, null, 2) + "\n");
  core.info(JSON.stringify(status));
};
