import { requireOwnId, requireUser } from "../_lib/auth.js";
import { validateFollow } from "../_lib/follows.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { FREE_TIER } from "../_lib/tiers.js";

function requestedId(request, payload, fallback) {
  const url = new URL(request.url);
  return String(
    (payload && payload.subscriber_id) || url.searchParams.get("subscriber_id") || fallback || "",
  ).trim();
}

export async function onRequestGet(context) {
  try {
    const { token, user } = await requireUser(context);
    const id = requestedId(context.request, null, user.id);
    requireOwnId(user.id, id);
    const rows = await supabaseRest(
      context.env,
      `/rest/v1/follows?subscriber_id=eq.${encodeURIComponent(id)}&select=*`,
      { token, schema: "alerts" },
    );
    return json({ items: Array.isArray(rows) ? rows : [], limit: FREE_TIER.follows });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPost(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const id = requestedId(context.request, payload, user.id);
    requireOwnId(user.id, id);
    const follow = validateFollow(payload);
    const existing = await supabaseRest(
      context.env,
      `/rest/v1/follows?subscriber_id=eq.${encodeURIComponent(id)}&select=id`,
      { token, schema: "alerts" },
    );
    if (Array.isArray(existing) && existing.length >= FREE_TIER.follows) {
      return json({ error: "follow limit reached" }, 403);
    }
    const created = await supabaseRest(context.env, "/rest/v1/follows", {
      method: "POST",
      body: { subscriber_id: id, ...follow },
      token,
      schema: "alerts",
    });
    return json({ follow: Array.isArray(created) ? created[0] : created }, 201);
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
  return methodNotAllowed("GET, POST");
}
