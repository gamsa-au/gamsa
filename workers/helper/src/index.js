// gamsa-helper (Dec 2026): starts gamsa.au's GitHub checks on time, files incoming email in the admin inbox,
// emails Ted about new admin sign-ins (see signins.js), and emails him if gamsa.au, GitHub's checks or the daily
// refresh stop (watchdog.js, the alarm that does not depend on GitHub).
// See README.md in this folder for what it does, its two secrets and how to check it is working.
import { due } from "./timetable.js";
import { handleEmail } from "./mail.js";
import { signinAlerts } from "./signins.js";
import { watchdog } from "./watchdog.js";
import { EmailMessage } from "cloudflare:email";

const GITHUB = "https://api.github.com";

function headers(env) {
  return {
    Authorization: "Bearer " + env.GITHUB_TOKEN,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "gamsa-helper",
  };
}

// Start one workflow on main. Returns the token's expiry date as GitHub reports it (for the expiry check).
async function start(env, file, inputs) {
  const res = await fetch(`${GITHUB}/repos/${env.REPO}/actions/workflows/${file}/dispatches`, {
    method: "POST",
    headers: { ...headers(env), "Content-Type": "application/json" },
    body: JSON.stringify({ ref: env.BRANCH || "main", inputs }),
  });
  if (!res.ok) console.error(`could not start ${file}: HTTP ${res.status} ${(await res.text()).slice(0, 300)}`);
  else console.log(`started ${file} ${JSON.stringify(inputs)}`);
  return res.headers.get("github-authentication-token-expiration") || "";
}

async function tokenExpiry(env) {
  const res = await fetch(`${GITHUB}/repos/${env.REPO}`, { headers: headers(env) });
  return res.headers.get("github-authentication-token-expiration") || (res.ok ? "never" : "unknown (HTTP " + res.status + ")");
}

export default {
  async scheduled(event, env, ctx) {
    try {   // admin sign-in emails first: a problem here must not stop the GitHub checks
      await signinAlerts(env, new Date(event.scheduledTime), EmailMessage);
    } catch (e) {
      console.error("sign-in emails: " + String((e && e.message) || e).slice(0, 200));
    }
    try {   // the watchdog too: a problem here must not stop the GitHub checks
      await watchdog(env, new Date(event.scheduledTime), EmailMessage);
    } catch (e) {
      console.error("watchdog: " + String((e && e.message) || e).slice(0, 200));
    }
    const jobs = due(new Date(event.scheduledTime));
    if (!jobs.length) return;
    if (!env.GITHUB_TOKEN) { console.error("GITHUB_TOKEN is not set: nothing started"); return; }
    let expires = "";
    for (const job of jobs) {
      try {   // one failure (GitHub busy, network) must not stop the other jobs due at this tick
        const inputs = { started_by: "cloudflare", ...job.inputs };
        if ("token_expires" in inputs) inputs.token_expires = expires || await tokenExpiry(env);
        expires = (await start(env, job.file, inputs)) || expires;
      } catch (e) {
        console.error(`could not start ${job.file}: ${String((e && e.message) || e).slice(0, 200)}`);
      }
    }
  },

  async email(message, env, ctx) {
    await handleEmail(message, env);
  },

  // No web pages: workers_dev is off, so this is only reached if a route is ever added by mistake.
  async fetch() {
    return new Response("Not found", { status: 404 });
  },
};
