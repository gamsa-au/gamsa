// Failed robot runs between two times, split into those that still need a look and those that have recovered.
// Recovered: the latest run of that workflow passed, or its file was changed on main after its last failure (fixed,
// waiting for its next run), or the workflow is gone. Used by weekly-digest.yml (what to list) and recheck.yml (when the
// digest can close). Tests: node --test tools/test_robots.mjs
module.exports = async ({github, context, core}, from, to) => {
  const where = {owner: context.repo.owner, repo: context.repo.repo}, day = (d) => d.toISOString().slice(0, 10), runs = [];
  // one query per bad result keeps each list small (GitHub caps a search at 1,000 runs)
  let sure = true;   // false when GitHub would not list some of them, so nothing should be closed on the strength of this
  for (const status of ["failure", "timed_out", "startup_failure"]) {
    try { runs.push(...await github.paginate(github.rest.actions.listWorkflowRunsForRepo, {...where, status, created: `${day(from)}..${day(to)}`, per_page: 100})); }
    catch (e) { sure = false; core.warning(`could not list ${status} runs: ${e.message}`); }
  }
  // A check that goes red on a proposed change (a pull request, or any branch but main) did its job, and whoever made the
  // change sees it there. It is not a robot failing, so it isn't listed here (28 Dec 2026).
  const failed = runs.filter((x) => new Date(x.created_at) >= from && new Date(x.created_at) <= to && x.name !== "Weekly digest" && x.event !== "pull_request" && (x.head_branch || "main") === "main");

  const newest = {};
  for (const x of failed) if (!newest[x.workflow_id] || x.created_at > newest[x.workflow_id].created_at) newest[x.workflow_id] = x;
  const recovered = new Set();
  for (const bad of Object.values(newest)) {
    try {
      const {data} = await github.rest.actions.listWorkflowRuns({...where, workflow_id: bad.workflow_id, status: "completed", per_page: 1});
      const last = data.workflow_runs[0];
      if (last && ["success", "skipped", "neutral"].includes(last.conclusion)) { recovered.add(bad.workflow_id); continue; }
      const {data: commits} = await github.rest.repos.listCommits({...where, sha: "main", path: bad.path, since: bad.created_at, per_page: 1});
      if (commits.length) recovered.add(bad.workflow_id);
    } catch (e) {
      if (e.status === 404) recovered.add(bad.workflow_id);
      else core.warning(`could not check ${bad.name}: ${e.message}`);   // not known to be fixed, so it still counts
    }
  }
  return {sure, still: failed.filter((x) => !recovered.has(x.workflow_id)), recovered: failed.filter((x) => recovered.has(x.workflow_id))};
};
