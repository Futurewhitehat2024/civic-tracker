import { requireOwnId, requireUser } from "../_lib/auth.js";
import { PRODUCTION_FLAGS, alertsEnabled, smsDeliveryEnabled } from "../_lib/flags.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { allowsFeature, planById } from "../_lib/tiers.js";

async function currentPlan(env, token, userId) {
  const rows = await supabaseRest(
    env,
    `/rest/v1/profiles?id=eq.${encodeURIComponent(userId)}&select=plan`,
    { token },
  );
  const profile = Array.isArray(rows) ? rows[0] : rows;
  return planById(profile && profile.plan);
}

function preferenceBody(payload, userId) {
  return {
    user_id: userId,
    email_enabled: payload.email_enabled === true,
    sms_enabled: payload.sms_enabled === true,
    sms_phone: payload.sms_phone ? String(payload.sms_phone).trim() : null,
    webhook_url: payload.webhook_url ? String(payload.webhook_url).trim() : null,
    cadence: ["instant", "daily", "weekly", "off"].includes(payload.cadence)
      ? payload.cadence
      : "daily",
    rulemaking: payload.rulemaking !== false,
    awards: payload.awards !== false,
    bills: payload.bills !== false,
    deadlines: payload.deadlines !== false,
    counties: payload.counties !== false,
    updated_at: new Date().toISOString(),
  };
}

export async function onRequestGet(context) {
  if (!alertsEnabled()) {
    return json({ error: "alerts are off", flags: PRODUCTION_FLAGS }, 404);
  }
  const url = new URL(context.request.url);
  try {
    const { token, user } = await requireUser(context);
    const subscriberId = String(url.searchParams.get("subscriber_id") || user.id).trim();
    requireOwnId(user.id, subscriberId);
    const plan = await currentPlan(context.env, token, user.id);
    const rows = await supabaseRest(
      context.env,
      `/rest/v1/alert_preferences?user_id=eq.${encodeURIComponent(subscriberId)}&select=*`,
      { token },
    );
    return json({
      flags: PRODUCTION_FLAGS,
      plan: plan.id,
      email_delivery: "free-tier",
      sms_delivery: smsDeliveryEnabled() ? "enabled" : "requires-approved-provider",
      rules: Array.isArray(rows) ? rows[0] || null : rows,
    });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export async function onRequestPost(context) {
  if (!alertsEnabled()) {
    return json({ error: "alerts are off", flags: PRODUCTION_FLAGS }, 404);
  }
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const plan = await currentPlan(context.env, token, user.id);
    const body = preferenceBody(payload, user.id);
    if (body.email_enabled && !allowsFeature(plan.id, "email_alerts")) {
      return json({ error: "email alerts start on the Pro plan", plan: plan.id }, 403);
    }
    if (body.webhook_url && !allowsFeature(plan.id, "webhook_alerts")) {
      return json({ error: "webhook alerts start on the Business plan", plan: plan.id }, 403);
    }
    if (body.sms_enabled && !body.sms_phone) {
      return json({ error: "SMS preference needs a phone number" }, 400);
    }
    const saved = await supabaseRest(context.env, "/rest/v1/alert_preferences", {
      method: "POST",
      body,
      token,
    });
    return json({
      flags: PRODUCTION_FLAGS,
      plan: plan.id,
      email_delivery: "free-tier",
      sms_delivery: "requires-approved-provider",
      rules: Array.isArray(saved) ? saved[0] : saved,
    });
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
