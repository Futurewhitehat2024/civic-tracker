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

function methodStatus(href) {
  return href.includes("select=") ? 200 : 201;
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
const watchlists = await load("functions/api/watchlists.js");
const searches = await load("functions/api/searches.js");
const dispatch = await load("functions/api/dispatch.js");
const authApi = await load("functions/api/auth.js");
const followLib = await load("functions/_lib/follows.js");
const tierLib = await load("functions/_lib/tiers.js");

const healthRes = await read(await health.onRequestGet(context("health")));
check("health ok", healthRes.status === 200 && healthRes.body.ok === true);
check("health names pages", healthRes.body.hosting === "cloudflare-pages");
check("health reports wave 10", healthRes.body.wave === 10);
check("health hides missing supabase", healthRes.body.supabase.configured === false);
check("health security header", healthRes.headers.get("X-Content-Type-Options") === "nosniff");

const flagsRes = await read(await flags.onRequestGet());
check("flags match production", flagsRes.body.flags["alerts.email"] === true);
check("sms delivery stays off", flagsRes.body.flags["alerts.sms"] === false);
check("money flags on", flagsRes.body.flags["money.spending"] === true);

const tiersRes = await read(await tiers.onRequestGet());
check("free tier id", tiersRes.body.tier.id === "free");
check("tier is data based", Array.isArray(tiersRes.body.tier.datasets));
check("no paid keys on free tier", tiersRes.body.tier.api_keys === 0);
check("catalog has three plans", Boolean(tiersRes.body.plans.pro && tiersRes.body.plans.business));
check("free history is 30 days", tiersRes.body.plans.free.history_days === 30);
check("pro syncs watchlists", tierLib.allowsFeature("pro", "watchlist_sync") === true);
check("free cannot export", tierLib.allowsFeature("free", "bulk_export") === false);
check("sms stays gated", tierLib.allowsFeature("business", "sms_alerts") === false);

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

const alertsUnsigned = await read(
  await alerts.onRequestGet(
    context("alerts", { url: "https://govwatcher.pages.dev/api/alerts?subscriber_id=abc" }),
  ),
);
check("alerts require sign in", alertsUnsigned.status === 401);

const authStatus = await read(await authApi.onRequestGet(context("auth")));
check("auth reports missing store", authStatus.body.configured === false);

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
  if (href.includes("/rest/v1/profiles")) {
    return new Response(
      JSON.stringify([{ id: "11111111-1111-4111-8111-111111111111", plan: "pro", display_name: "Ada" }]),
      { status: href.includes("select=") ? 200 : 201 },
    );
  }
  if (href.includes("/rest/v1/watchlists")) {
    return new Response(JSON.stringify([{ id: "w1", target_id: "federal", label: "Federal" }]), {
      status: methodStatus(href),
    });
  }
  if (href.includes("/rest/v1/saved_searches")) {
    return new Response(JSON.stringify([]), { status: 200 });
  }
  if (href.includes("/rest/v1/alert_preferences")) {
    return new Response(JSON.stringify([{ user_id: "11111111-1111-4111-8111-111111111111", email_enabled: true }]), {
      status: 200,
    });
  }
  if (href.includes("/rest/v1/alert_dispatch_queue")) {
    return new Response(JSON.stringify([{ id: "q1" }]), { status: 201 });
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

const watch = await read(
  await watchlists.onRequestGet(
    context("watchlists", {
      url: "https://govwatcher.pages.dev/api/watchlists",
      env,
      headers: auth,
    }),
  ),
);
check("pro watchlist syncs", watch.status === 200 && watch.body.sync === true);

const saved = await read(
  await searches.onRequestGet(
    context("searches", {
      url: "https://govwatcher.pages.dev/api/searches",
      env,
      headers: auth,
    }),
  ),
);
check("saved searches list", saved.status === 200 && Array.isArray(saved.body.items));

const smsHold = await read(
  await dispatch.onRequestPost(
    context("dispatch", {
      method: "POST",
      url: "https://govwatcher.pages.dev/api/dispatch",
      env,
      headers: auth,
      body: { channel: "sms" },
    }),
  ),
);
check("sms dispatch stays held", smsHold.status === 200 && smsHold.body.status === "held");

globalThis.fetch = originalFetch;

const failed = results.filter((item) => !item.ok);
for (const item of results) {
  console.log(`${item.ok ? "ok" : "FAIL"} ${item.name}${item.detail ? " " + item.detail : ""}`);
}
if (failed.length) {
  process.exit(1);
}
