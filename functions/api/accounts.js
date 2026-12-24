import { isUuid, requireUser } from "../_lib/auth.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { planById } from "../_lib/tiers.js";

function requireAdult(payload) {
  if (payload.age_18_confirmed !== true) {
    const error = new Error("Signup requires confirmation that the person is 18 or older.");
    error.status = 400;
    throw error;
  }
}

async function loadProfile(env, token, userId) {
  const rows = await supabaseRest(
    env,
    `/rest/v1/profiles?id=eq.${encodeURIComponent(userId)}&select=*`,
    { token },
  );
  return Array.isArray(rows) ? rows[0] || null : rows;
}

export async function onRequestGet(context) {
  try {
    const { token, user } = await requireUser(context);
    const profile = await loadProfile(context.env, token, user.id);
    const plan = planById(profile && profile.plan);
    return json({
      account: {
        id: user.id,
        email: user.email || (profile && profile.email) || null,
        display_name: (profile && profile.display_name) || "Reader",
        plan: plan.id,
        local_jurisdiction: (profile && profile.local_jurisdiction) || null,
      },
      tier: plan,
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
    const displayName = String(payload.display_name || payload.name || "Reader").trim() || "Reader";
    const timezone = String(payload.timezone || "America/New_York");
    const profileRow = {
      id: subscriberId,
      display_name: displayName,
      email: user.email || null,
      plan: "free",
      tier: "free",
      age_18_confirmed: true,
      local_jurisdiction: payload.local_jurisdiction || null,
    };
    let profile;
    try {
      profile = await supabaseRest(context.env, "/rest/v1/profiles", {
        method: "POST",
        body: profileRow,
        token,
      });
    } catch (error) {
      if (error.status !== 409) {
        throw error;
      }
      profile = await loadProfile(context.env, token, user.id);
    }
    try {
      await supabaseRest(context.env, "/rest/v1/subscribers", {
        method: "POST",
        body: {
          id: subscriberId,
          age_18_confirmed: true,
          age_confirmed_at: new Date().toISOString(),
          timezone,
        },
        token,
        schema: "alerts",
      });
    } catch {
      /* Older alert schema may be absent until that migration is applied. */
    }
    const saved = Array.isArray(profile) ? profile[0] : profile;
    return json({ account: saved, tier: planById(saved && saved.plan) }, 201);
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPatch(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const patch = {};
    if (payload.display_name) {
      patch.display_name = String(payload.display_name).trim();
    }
    if (payload.local_jurisdiction !== undefined) {
      patch.local_jurisdiction = payload.local_jurisdiction
        ? String(payload.local_jurisdiction).trim()
        : null;
    }
    const updated = await supabaseRest(
      context.env,
      `/rest/v1/profiles?id=eq.${encodeURIComponent(user.id)}`,
      { method: "PATCH", body: patch, token },
    );
    const profile = Array.isArray(updated) ? updated[0] : updated;
    return json({ account: profile, tier: planById(profile && profile.plan) });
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
  if (context.request.method === "PATCH") {
    return onRequestPatch(context);
  }
  return methodNotAllowed("GET, POST, PATCH");
}
