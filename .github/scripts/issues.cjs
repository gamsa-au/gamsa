// The one way a robot opens, updates and closes its problem issue (GitHub emails each new issue and comment).
// One open issue per label. Used inside actions/github-script, after actions/checkout:
//
//   const issues = require("./.github/scripts/issues.cjs")({github, context});
//   await issues.found("links", "Needs a look: ...", body);      opens the issue, or adds a comment to the open one
//   await issues.found("live", title, body, {quiet: true});      says nothing if the issue is already open
//   await issues.fixed("links", "Works again. Closing.");        closes it, with that last comment
//
// Tests: node --test tools/test_robots.mjs
module.exports = ({github, context}) => {
  const where = {owner: context.repo.owner, repo: context.repo.repo};
  const run = `${context.serverUrl}/${where.owner}/${where.repo}/actions/runs/${context.runId}`;   // a link to this run

  const open = async (label) => (await github.rest.issues.listForRepo({...where, state: "open", labels: label, per_page: 100})).data;
  const create = (label, title, body) => github.rest.issues.create({...where, labels: [label], title, body});
  const comment = (issue, body) => github.rest.issues.createComment({...where, issue_number: issue.number, body});
  const edit = (issue, body) => github.rest.issues.update({...where, issue_number: issue.number, body});   // no email
  const close = async (issue, body) => {
    if (body) await comment(issue, body);
    await github.rest.issues.update({...where, issue_number: issue.number, state: "closed", state_reason: "completed"});
  };

  // again: what to do when the issue is already open. By default its text is added as a comment.
  const found = async (label, title, body, {quiet = false, again = body} = {}) => {
    const [issue] = await open(label);
    if (!issue) await create(label, title, body);
    else if (!quiet) await comment(issue, again);
  };
  const fixed = async (label, body) => { for (const issue of await open(label)) await close(issue, body); };

  // everything written on an issue so far, as one text
  const notes = async (issue) => [issue.body, ...(await github.rest.issues.listComments({...where, issue_number: issue.number, per_page: 100})).data
    .map((c) => c.body)].filter(Boolean).join("\n");

  return {run, open, notes, create, comment, edit, close, found, fixed};
};
