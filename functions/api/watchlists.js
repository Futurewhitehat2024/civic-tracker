import { requireUser } from "../_lib/auth.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { allowsFeature, planById } from "../_lib/tiers.js";

const KINDS = new Set(["rulemaking", "award", "bill", "deadline", "county", "feed", "search"]);

async function currentPlan(env, token, userId) {
  const rows = await supabaseRest(
    env,
    `/rest/v1/profiles?id=eq.${encodeURIComponent(userId)}&select=plan,local_jurisdiction`,
    { token },
  );
  const profile = Array.isArray(rows) ? rows[0] : rows;
  return {
    plan: planById(profile && profile.plan),
    local: (profile && profile.local_jurisdiction) || null,
  };
}

function validateItem(payload) {
  const kind = String(payload.kind || "feed").trim().toLowerCase();
  if (!KINDS.has(kind)) {
    const error = new Error("unknown watchlist kind");
    error.status = 400;
    throw error;
  }
  const target = String(payload.target_id || payload.id || "").trim();
  if (target.length < 2) {
    const error = new Error("watchlist target is too short");
    error.status = 400;
    throw error;
  }
  return {
    kind,
    target_id: target,
    label: String(payload.label || target).trim() || target,
    jurisdiction: payload.jurisdiction ? String(payload.jurisdiction).trim() : null,
  };
}

export async function onRequestGet(context) {
  try {
    const { token, user } = await requireUser(context);
    const { plan } = await currentPlan(context.env, token, user.id);
    if (!allowsFeature(plan.id, "watchlist_sync")) {
      return json({
        items: [],
        sync: false,
        plan: plan.id,
        note: "Free watchlists stay in this browser. Pro and Business sync the watchlist to the account.",
      });
    }
    const rows = await supabaseRest(
      context.env,
      `/rest/v1/watchlists?user_id=eq.${encodeURIComponent(user.id)}&select=*&order=created_at.desc`,
      { token },
    );
    return json({ items: Array.isArray(rows) ? rows : [], sync: true, plan: plan.id });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPost(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const { plan, local } = await currentPlan(context.env, token, user.id);
    const item = validateItem(payload);
    if (!allowsFeature(plan.id, "watchlist_sync")) {
      return json({ error: "synced watchlists start on the Pro plan", plan: plan.id }, 403);
    }
    if (
      plan.state_local_feeds === 1 &&
      item.jurisdiction &&
      item.jurisdiction !== "federal" &&
      local &&
      item.jurisdiction !== local
    ) {
      return json({ error: "Free plan follows federal records plus one state or local feed" }, 403);
    }
    const created = await supabaseRest(context.env, "/rest/v1/watchlists", {
      method: "POST",
      body: { user_id: user.id, ...item },
      token,
    });
    return json({ item: Array.isArray(created) ? created[0] : created, plan: plan.id }, 201);
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestDelete(context) {
  try {
    const { token, user } = await requireUser(context);
    const url = new URL(context.request.url);
    const id = String(url.searchParams.get("id") || "").trim();
    if (!id) {
      return json({ error: "watchlist id is required" }, 400);
    }
    await supabaseRest(
      context.env,
      `/rest/v1/watchlists?id=eq.${encodeURIComponent(id)}&user_id=eq.${encodeURIComponent(user.id)}`,
      { method: "DELETE", token },
    );
    return json({ ok: true });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet(context);
  }
  if (context.request.method === "POST") {
    return onRequestPost(context);
  }
  if (context.request.method === "DELETE") {
    return onRequestDelete(context);
  }
  return methodNotAllowed("GET, POST, DELETE");
}
