import { requireUser } from "../_lib/auth.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { planById, savedSearchLimit } from "../_lib/tiers.js";

async function currentPlan(env, token, userId) {
  const rows = await supabaseRest(
    env,
    `/rest/v1/profiles?id=eq.${encodeURIComponent(userId)}&select=plan`,
    { token },
  );
  const profile = Array.isArray(rows) ? rows[0] : rows;
  return planById(profile && profile.plan);
}

export async function onRequestGet(context) {
  try {
    const { token, user } = await requireUser(context);
    const plan = await currentPlan(context.env, token, user.id);
    const rows = await supabaseRest(
      context.env,
      `/rest/v1/saved_searches?user_id=eq.${encodeURIComponent(user.id)}&select=*&order=created_at.desc`,
      { token },
    );
    return json({
      items: Array.isArray(rows) ? rows : [],
      limit: savedSearchLimit(plan.id),
      plan: plan.id,
    });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPost(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const plan = await currentPlan(context.env, token, user.id);
    const query = String(payload.query || "").trim();
    if (query.length < 2) {
      return json({ error: "saved search needs at least 2 characters" }, 400);
    }
    const existing = await supabaseRest(
      context.env,
      `/rest/v1/saved_searches?user_id=eq.${encodeURIComponent(user.id)}&select=id`,
      { token },
    );
    if (Array.isArray(existing) && existing.length >= savedSearchLimit(plan.id)) {
      return json({ error: "saved search limit reached", limit: savedSearchLimit(plan.id) }, 403);
    }
    const created = await supabaseRest(context.env, "/rest/v1/saved_searches", {
      method: "POST",
      body: {
        user_id: user.id,
        name: String(payload.name || query).trim() || query,
        query,
        filters: payload.filters && typeof payload.filters === "object" ? payload.filters : {},
      },
      token,
    });
    return json({ item: Array.isArray(created) ? created[0] : created }, 201);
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
      return json({ error: "saved search id is required" }, 400);
    }
    await supabaseRest(
      context.env,
      `/rest/v1/saved_searches?id=eq.${encodeURIComponent(id)}&user_id=eq.${encodeURIComponent(user.id)}`,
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
