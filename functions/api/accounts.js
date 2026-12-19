import { isUuid, requireUser } from "../_lib/auth.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { publicTier } from "../_lib/tiers.js";

function requireAdult(payload) {
  if (payload.age_18_confirmed !== true) {
    const error = new Error("Signup requires confirmation that the person is 18 or older.");
    error.status = 400;
    throw error;
  }
}

export async function onRequestGet(context) {
  try {
    const { user } = await requireUser(context);
    return json({
      account: { id: user.id, email: user.email || null },
      tier: publicTier(),
    });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPost(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    requireAdult(payload);
    const subscriberId = String(payload.subscriber_id || user.id).trim();
    if (!isUuid(subscriberId) || subscriberId !== user.id) {
      return json({ error: "subscriber id must match the signed-in account" }, 403);
    }
    const timezone = String(payload.timezone || "America/New_York");
    const row = {
      id: subscriberId,
      age_18_confirmed: true,
      age_confirmed_at: new Date().toISOString(),
      timezone,
    };
    const created = await supabaseRest(context.env, "/rest/v1/subscribers", {
      method: "POST",
      body: row,
      token,
      schema: "alerts",
    });
    return json({ account: Array.isArray(created) ? created[0] : created, tier: publicTier() }, 201);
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
