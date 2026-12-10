// PRO: scrape active Instagram stories with the campaign context built in,
// zero dependencies (Node 18+).
//
// Usage:
//   export APIFY_TOKEN=your_token_here
//   node scrape-stories-pro.mjs adidas eater
//
// Each story also carries the sponsor brand, the feed post it promotes,
// poll and slider votes, the place sticker and the account's type and
// category. An empty dataset alone is ambiguous ("no active stories" and
// "run refused" both produce zero items), so the run's OUTPUT record is read
// too.

const ACTOR = "intropix~instagram-stories-scraper-pro";
const API = "https://api.apify.com/v2";

async function apiFetch(path, token, options = {}) {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      // Sent as a header, not a query string, so the token stays out of logs.
      Authorization: `Bearer ${token}`,
      ...(options.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw new Error(`Apify API ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

async function scrapeStoriesPro(usernames, maxResults = 10) {
  const token = process.env.APIFY_TOKEN;
  if (!token) {
    throw new Error("APIFY_TOKEN is not set. Export it before running.");
  }

  // maxResults is the most stories per account; every account is checked.
  let { data: run } = await apiFetch(
    `/acts/${ACTOR}/runs?waitForFinish=60`,
    token,
    { method: "POST", body: JSON.stringify({ usernames, maxResults }) }
  );
  // waitForFinish caps at 60s per call, so keep waiting while it runs.
  while (run.status === "RUNNING" || run.status === "READY") {
    ({ data: run } = await apiFetch(
      `/actor-runs/${run.id}?waitForFinish=60`,
      token
    ));
  }
  if (run.status !== "SUCCEEDED") {
    throw new Error(`run finished with status ${run.status}`);
  }

  const output = await apiFetch(
    `/key-value-stores/${run.defaultKeyValueStoreId}/records/OUTPUT`,
    token
  ).catch(() => null);

  if (output?.outcome === "denied") {
    console.error(`run refused (${output.reason}): ${output.message}`);
    return [];
  }

  return apiFetch(`/datasets/${run.defaultDatasetId}/items`, token);
}

const usernames = process.argv.slice(2);
const stories = await scrapeStoriesPro(usernames.length ? usernames : ["adidas"]);

console.log(`${stories.length} active stories`);
for (const s of stories) {
  console.log(
    `@${s.username} (${s.account_type}) [${s.media_type}] posted ${s.taken_at}`
  );
  if (s.sponsor_usernames?.length) {
    console.log(`  paid partnership with: ${s.sponsor_usernames.join(", ")}`);
  }
  if (s.reshared_post_shortcode) {
    console.log(`  promotes post: https://www.instagram.com/p/${s.reshared_post_shortcode}/`);
  }
  for (const p of s.polls ?? []) {
    const votes = (p.options ?? []).map((o) => `${o.text}: ${o.votes}`).join(", ");
    console.log(`  poll (${p.total_votes} votes): ${votes}`);
  }
  for (const sl of s.sliders ?? []) {
    console.log(`  slider ${sl.emoji}: average ${sl.average}, ${sl.votes} votes`);
  }
  if (s.location) {
    console.log(
      `  place: ${s.location.name} (${s.location.latitude}, ${s.location.longitude})`
    );
  }
}
