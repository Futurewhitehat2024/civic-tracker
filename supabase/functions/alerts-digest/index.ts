const SENDS = "off";
const FEEDS: ReadonlyArray<readonly [string, string]> = [
  ["federal", "https://futurewhitehat2024.github.io/civic-tracker/data/federal.json"],
  ["status", "https://futurewhitehat2024.github.io/civic-tracker/data/status.json"],
];

function json(body: Record<string, string | boolean>, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

Deno.serve(async (request: Request) => {
  if (SENDS !== "off") {
    return json({ ok: false, sends: SENDS }, 403);
  }
  const secret = Deno.env.get("ALERTS_CRON_SECRET") ?? "";
  if (!secret || request.headers.get("x-alerts-cron") !== secret) {
    return json({ ok: false, sends: "off", reason: "cron secret is not configured" }, 503);
  }
  const url = Deno.env.get("SUPABASE_URL");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!url || !key) {
    return json({ ok: false, sends: "off", reason: "supabase env is not set" }, 503);
  }
  for (const [name, feedUrl] of FEEDS) {
    const response = await fetch(feedUrl);
    if (!response.ok) {
      return json({ ok: false, sends: "off", feed: name }, 502);
    }
    const payload = await response.json();
    const saved = await fetch(`${url}/rest/v1/rpc/save_feed_snapshot`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        apikey: key,
        authorization: `Bearer ${key}`,
      },
      body: JSON.stringify({ feed_name: name, payload }),
    });
    if (!saved.ok) {
      return json({ ok: false, sends: "off", feed: name }, 502);
    }
  }
  const scheduled = await fetch(`${url}/rest/v1/rpc/run_scheduled_digests`, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      apikey: key,
      authorization: `Bearer ${key}`,
    },
    body: "{}",
  });
  if (!scheduled.ok) {
    return json({ ok: false, sends: "off", reason: "digest job failed" }, 502);
  }
  return json({ ok: true, sends: "off" }, 200);
});
