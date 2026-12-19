import { pathToFileURL } from "node:url";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

function context(file, { method = "GET", url, body, env = {}, headers = {} } = {}) {
  const request = new Request(url || "https://govwatcher.pages.dev/api/health", {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return {
    request,
    env,
    params: {},
    data: {},
    next: async () => new Response("next"),
    waitUntil() {},
  };
}

async function load(rel) {
  return import(pathToFileURL(path.join(root, rel)).href);
}

async function read(response) {
  return { status: response.status, body: await response.json(), headers: response.headers };
}

const results = [];

function check(name, condition, detail) {
  results.push({ name, ok: Boolean(condition), detail: detail || "" });
}

const health = await load("functions/api/health.js");
const flags = await load("functions/api/flags.js");
const tiers = await load("functions/api/tiers.js");
const accounts = await load("functions/api/accounts.js");
const follows = await load("functions/api/follows.js");
const alerts = await load("functions/api/alerts.js");
const followLib = await load("functions/_lib/follows.js");

const healthRes = await read(await health.onRequestGet(context("health")));
check("health ok", healthRes.status === 200 && healthRes.body.ok === true);
check("health names pages", healthRes.body.hosting === "cloudflare-pages");
check("health hides missing supabase", healthRes.body.supabase.configured === false);
check("health security header", healthRes.headers.get("X-Content-Type-Options") === "nosniff");

const flagsRes = await read(await flags.onRequestGet());
check("flags match production", flagsRes.body.flags["alerts.email"] === false);
check("money flags on", flagsRes.body.flags["money.spending"] === true);

const tiersRes = await read(await tiers.onRequestGet());
check("public tier only", tiersRes.body.tier.id === "public");
check("tier is data based", Array.isArray(tiersRes.body.tier.datasets));
check("no paid keys on free tier", tiersRes.body.tier.api_keys === 0);

const unsigned = await read(
  await accounts.onRequestPost(
    context("accounts", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/accounts",
      body: { subscriber_id: "abc", age_18_confirmed: true },
    }),
  ),
);
check("accounts require sign in", unsigned.status === 401);

let tradeRejected = false;
try {
  followLib.validateFollow({ kind: "trade", target_id: "AAPL" });
} catch (error) {
  tradeRejected = error.status === 400;
}
check("trade follows rejected", tradeRejected);

const alertsOff = await read(
  await alerts.onRequestGet(
    context("alerts", { url: "https://govwatcher.pages.dev/api/alerts?subscriber_id=abc" }),
  ),
);
check("alerts stay off", alertsOff.status === 404 && alertsOff.body.error === "alerts are off");

const originalFetch = globalThis.fetch;
globalThis.fetch = async (url) => {
  const href = String(url);
  if (href.endsWith("/auth/v1/health")) {
    return new Response("{}", { status: 200 });
  }
  if (href.endsWith("/auth/v1/user")) {
    return new Response(JSON.stringify({ id: "11111111-1111-4111-8111-111111111111" }), {
      status: 200,
    });
  }
  if (href.includes("/rest/v1/subscribers")) {
    return new Response(JSON.stringify([{ id: "11111111-1111-4111-8111-111111111111" }]), {
      status: 201,
    });
  }
  if (href.includes("/rest/v1/follows") && href.includes("select=id")) {
    return new Response(JSON.stringify([]), { status: 200 });
  }
  if (href.includes("/rest/v1/follows")) {
    return new Response(JSON.stringify([{ id: "f1", kind: "bill" }]), { status: 201 });
  }
  return new Response("{}", { status: 404 });
};

const env = {
  SUPABASE_URL: "https://wtxnczjtsmxriwystrtg.supabase.co",
  SUPABASE_ANON_KEY: "test-anon-key",
};

const healthLive = await read(await health.onRequestGet(context("health", { env })));
check("health sees configured supabase", healthLive.body.supabase.configured === true);
check("health supabase reachable", healthLive.body.supabase.reachable === true);

const auth = { Authorization: "Bearer user-token" };
const underage = await read(
  await accounts.onRequestPost(
    context("accounts", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/accounts",
      env,
      headers: auth,
      body: { age_18_confirmed: false },
    }),
  ),
);
check("accounts require 18+", underage.status === 400);

const created = await read(
  await accounts.onRequestPost(
    context("accounts", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/accounts",
      env,
      headers: auth,
      body: { age_18_confirmed: true, timezone: "America/New_York" },
    }),
  ),
);
check("account create uses store", created.status === 201);

const stolen = await read(
  await follows.onRequestPost(
    context("follows", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/follows",
      env,
      headers: auth,
      body: {
        subscriber_id: "22222222-2222-4222-8222-222222222222",
        kind: "bill",
        target_id: "hr1",
        label: "H.R. 1",
      },
    }),
  ),
);
check("follows reject another subscriber", stolen.status === 403);

const follow = await read(
  await follows.onRequestPost(
    context("follows", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/follows",
      env,
      headers: auth,
      body: { kind: "bill", target_id: "hr1", label: "H.R. 1" },
    }),
  ),
);
check("follow create uses store", follow.status === 201);

globalThis.fetch = originalFetch;

const failed = results.filter((item) => !item.ok);
for (const item of results) {
  console.log(`${item.ok ? "ok" : "FAIL"} ${item.name}${item.detail ? " " + item.detail : ""}`);
}
if (failed.length) {
  process.exit(1);
}
