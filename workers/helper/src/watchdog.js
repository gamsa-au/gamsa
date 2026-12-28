// Watchdog (21 Dec 2026, Ted: "do 1 and 2"). Every 15 minutes, on the same timer, the helper checks three things
// that GitHub's own robots cannot report when GitHub itself is the problem:
//
//   site     gamsa.au answers and shows its page (the same test as the GitHub uptime check)
//   github   GitHub's uptime check has finished well in the last 2 hours (so GitHub's robots are still running)
//   refresh  the daily data refresh finished in the last 36 hours (data/status.json)
//
// When one goes wrong it emails the GAMSA Gmail straight from Cloudflare (no GitHub involved), and once more when it
// is fine again. "site" and "github" wait for two failed checks in a row (15 minutes apart) so a blip sends nothing.
// What it last saw is kept in the site's database (table helper_watch), so each problem sends one email, not one
// every 15 minutes. Since UptimeRobot was closed (Dec 2026), this is the check that does not depend on GitHub.
// It cannot email if all of Cloudflare is down at once: see https://www.cloudflarestatus.com.

export const FROM = "site-watch@gamsa.au";
export const SITE = "https://gamsa.au/";
const GITHUB_HOURS = 2, REFRESH_HOURS = 36;

export const SCHEMA = "CREATE TABLE IF NOT EXISTS helper_watch (name TEXT PRIMARY KEY, fails INTEGER NOT NULL DEFAULT 0, " +
  "alerted INTEGER NOT NULL DEFAULT 0, detail TEXT, changed TEXT)";

const TEXT = {
  site: {
    bad: "gamsa.au is down",
    good: "gamsa.au is back up",
    what: "gamsa.au did not load twice in a row, 15 minutes apart. Check https://gamsa.au on your phone, then " +
      "https://www.cloudflarestatus.com and Cloudflare > Workers & Pages > gamsa > Deployments (handover guide, job 5).",
  },
  github: {
    bad: "GitHub's checks have stopped",
    good: "GitHub's checks are running again",
    what: "GitHub's uptime check has not finished well for over " + GITHUB_HOURS + " hours, so GitHub's robots (and " +
      "their alert emails) may have stopped. Look at https://www.githubstatus.com and the Actions tab of " +
      "github.com/gamsa-au/gamsa. If GitHub is fine, the helper's GitHub token may have run out (workers/helper/README.md).",
  },
  refresh: {
    bad: "the daily data refresh has stopped",
    good: "the daily data refresh is running again",
    what: "The daily data refresh has not finished for over " + REFRESH_HOURS + " hours, so supply information on " +
      "gamsa.au is getting old. Look at the Actions tab of github.com/gamsa-au/gamsa, \"Refresh site data\" (job 6).",
  },
};

const oneLine = (s, n = 300) => String(s == null ? "" : s).replace(/[\r\n\t]+/g, " ").trim().slice(0, n);

export function watchEmail(name, ok, detail, to, now) {
  const t = TEXT[name];
  const subject = ok ? `Fixed: ${t.good}` : `Needs a look: ${t.bad}`;
  const body = ok
    ? [`Good news: ${t.good}.`, "", "Last check: " + oneLine(detail), "", "Nothing to do."]
    : [`${t.bad[0].toUpperCase() + t.bad.slice(1)}.`, "", "What the helper saw: " + oneLine(detail), "", t.what, "",
       "You get one more email when it is fixed. This comes from the gamsa-helper Worker on Cloudflare " +
       "(workers/helper/src/watchdog.js), not from GitHub."];
  return [
    `From: GAMSA site watch <${FROM}>`,
    `To: ${oneLine(to).replace(/[^\x20-\x7e]/g, "?")}`,
    `Subject: ${subject}`,
    `Date: ${now.toUTCString()}`,
    `Message-ID: <watch-${name}-${now.getTime()}@gamsa.au>`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=utf-8",
    "Content-Transfer-Encoding: 8bit",
    "",
    body.join("\r\n"),
    "",
  ].join("\r\n");
}

async function timed(fetcher, url, init = {}, ms = 20000) {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), ms);
  try { return await fetcher(url, { ...init, signal: ac.signal }); } finally { clearTimeout(t); }
}

// Each check returns { ok, detail } or null when it could not tell (then nothing changes).
export async function checkSite(fetcher, now) {
  try {
    const res = await timed(fetcher, SITE + "?watch=" + now.getTime(), { headers: { "User-Agent": "gamsa-helper watchdog" } });
    const body = res.ok ? await res.text() : "";
    const ok = res.status === 200 && body.includes('class="view on"');
    return { ok, detail: ok ? "home page loaded (HTTP 200)" : `home page: HTTP ${res.status}${res.ok ? ", page content missing" : ""}` };
  } catch (e) {
    return { ok: false, detail: "home page did not answer (" + oneLine((e && e.name) || e, 60) + ")" };
  }
}

// It asks for GitHub's plain list of the newest runs and looks for a good one itself. Do not add a filter such as
// status=success to the address: GitHub treats a filtered list as a search, and on 24 and 25 Dec 2026 its answer was
// days old five times, which sent five false "checks have stopped" emails. 20 runs go back about 4 hours.
// The three newest are asked for first, and are nearly always enough: reading 20 took most of the 10 ms of computer time a
// free Worker has each time (28 Dec 2026).
export async function checkGithub(fetcher, env, now) {
  if (!env.GITHUB_TOKEN) return null;
  try {
    let run = null;
    for (const n of [3, 20]) {
      const res = await timed(fetcher, `https://api.github.com/repos/${env.REPO}/actions/workflows/uptime.yml/runs?per_page=${n}`, {
        headers: { Authorization: "Bearer " + env.GITHUB_TOKEN, Accept: "application/vnd.github+json", "User-Agent": "gamsa-helper" },
      });
      if (res.status >= 500 || res.status === 429) return null;   // GitHub is having trouble answering: ask again next time
      if (!res.ok) return { ok: false, detail: `GitHub answered HTTP ${res.status} when asked for the uptime check's runs` };
      run = ((await res.json()).workflow_runs || []).find((r) => r.conclusion === "success");
      if (run) break;
    }
    const at = run && Date.parse(run.updated_at || run.created_at);
    if (!at) return { ok: false, detail: "none of the last 20 uptime checks finished well" };
    const h = (now.getTime() - at) / 3.6e6;
    return { ok: h < GITHUB_HOURS, detail: `last good uptime check ${h.toFixed(1)} hours ago` };
  } catch (e) {
    return null;   // GitHub did not answer this time: the next tick asks again
  }
}

export async function checkRefresh(fetcher, env, now) {
  try {
    const res = await timed(fetcher, `https://raw.githubusercontent.com/${env.REPO}/${env.BRANCH || "main"}/data/status.json`,
      { headers: { "User-Agent": "gamsa-helper" } });
    if (!res.ok) return null;
    const at = Date.parse((await res.json()).finishedAt || "");
    if (!at) return null;
    const h = (now.getTime() - at) / 3.6e6;
    return { ok: h < REFRESH_HOURS, detail: `last daily refresh finished ${h.toFixed(0)} hours ago` };
  } catch (e) {
    return null;
  }
}

// Called from the 15-minute timer. fetcher and EmailMessage are passed in so the tests can run in Node.
export async function watchdog(env, now, EmailMessage, fetcher = fetch) {
  if (!env.DB) return;
  await env.DB.prepare(SCHEMA).run();
  const rows = (await env.DB.prepare("SELECT name, fails, alerted FROM helper_watch").all()).results || [];
  const state = Object.fromEntries(rows.map((r) => [r.name, r]));
  const results = {
    site: await checkSite(fetcher, now),
    github: await checkGithub(fetcher, env, now),
    refresh: await checkRefresh(fetcher, env, now),
  };
  for (const [name, r] of Object.entries(results)) {
    if (!r) continue;
    const was = state[name] || { fails: 0, alerted: 0 };
    const fails = r.ok ? 0 : was.fails + 1;
    let alerted = was.alerted;
    const needed = name === "refresh" ? 1 : 2;
    let send = null;
    if (!r.ok && !was.alerted && fails >= needed) { send = false; alerted = 1; }
    if (r.ok && was.alerted) { send = true; alerted = 0; }
    if (send !== null) {
      if (!env.SEND_EMAIL || !env.FORWARD_TO) { console.error("watchdog: SEND_EMAIL or FORWARD_TO is missing"); continue; }
      await env.SEND_EMAIL.send(new EmailMessage(FROM, env.FORWARD_TO, watchEmail(name, send, r.detail, env.FORWARD_TO, now)));
      console.log(`watchdog: ${name} ${send ? "fixed" : "problem"} email sent (${r.detail})`);
    }
    if (fails !== was.fails || alerted !== was.alerted) {
      await env.DB.prepare("INSERT INTO helper_watch (name, fails, alerted, detail, changed) VALUES (?1, ?2, ?3, ?4, ?5) " +
        "ON CONFLICT(name) DO UPDATE SET fails = ?2, alerted = ?3, detail = ?4, changed = ?5")
        .bind(name, fails, alerted, oneLine(r.detail, 200), now.toISOString()).run();
    }
  }
}
