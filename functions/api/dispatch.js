import { requireUser } from "../_lib/auth.js";
import { smsDeliveryEnabled } from "../_lib/flags.js";
import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { allowsFeature, planById } from "../_lib/tiers.js";

async function currentPlan(env, token, userId) {
  const rows = await supabaseRest(
    env,
    `/rest/v1/profiles?id=eq.${encodeURIComponent(userId)}&select=plan,email`,
    { token },
  );
  return Array.isArray(rows) ? rows[0] || { plan: "free" } : rows || { plan: "free" };
}

async function queue(env, token, row) {
  try {
    await supabaseRest(env, "/rest/v1/alert_dispatch_queue", {
      method: "POST",
      body: row,
      token,
    });
  } catch {
    /* Queue table is present after the Wave 2 migration is applied. */
  }
}

export async function onRequestPost(context) {
  try {
    const { token, user } = await requireUser(context);
    const payload = await readJson(context.request);
    const profile = await currentPlan(context.env, token, user.id);
    const plan = planById(profile.plan);
    const channel = String(payload.channel || "email").trim().toLowerCase();
    if (channel === "sms") {
      await queue(context.env, token, {
        user_id: user.id,
        channel: "sms",
        payload,
        status: "held",
      });
      return json({
        channel: "sms",
        status: "held",
        delivery: smsDeliveryEnabled() ? "enabled" : "requires-approved-provider",
        note: "SMS alerts require an approved SMS provider.",
      });
    }
    if (channel === "webhook") {
      if (!allowsFeature(plan.id, "webhook_alerts")) {
        return json({ error: "webhook alerts start on the Business plan" }, 403);
      }
      const hook = String(payload.webhook_url || context.env.ALERT_WEBHOOK_URL || "").trim();
      if (!hook) {
        await queue(context.env, token, {
          user_id: user.id,
          channel: "webhook",
          payload,
          status: "queued",
        });
        return json({ channel: "webhook", status: "queued", delivery: "hook-ready" });
      }
      const response = await fetch(hook, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: user.id, ...payload }),
      });
      return json({
        channel: "webhook",
        status: response.ok ? "sent" : "queued",
        delivery: "webhook",
      });
    }
    if (!allowsFeature(plan.id, "email_alerts")) {
      return json({ error: "email alerts start on the Pro plan", plan: plan.id }, 403);
    }
    const emailHook = String(context.env.EMAIL_WEBHOOK_URL || "").trim();
    const message = {
      to: profile.email || user.email || null,
      subject: String(payload.subject || "GovWatcher alert"),
      body: String(payload.body || "A followed record changed."),
    };
    if (!emailHook) {
      await queue(context.env, token, {
        user_id: user.id,
        channel: "email",
        payload: message,
        status: "queued",
      });
      return json({
        channel: "email",
        status: "queued",
        delivery: "free-tier",
        note: "Email alerts use free-tier delivery. Set EMAIL_WEBHOOK_URL to send through the approved free hook.",
      });
    }
    const response = await fetch(emailHook, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(context.env.EMAIL_WEBHOOK_SECRET
          ? { Authorization: `Bearer ${context.env.EMAIL_WEBHOOK_SECRET}` }
          : {}),
      },
      body: JSON.stringify(message),
    });
    await queue(context.env, token, {
      user_id: user.id,
      channel: "email",
      payload: message,
      status: response.ok ? "sent" : "queued",
    });
    return json({
      channel: "email",
      status: response.ok ? "sent" : "queued",
      delivery: "free-tier",
    });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export function onRequest(context) {
  if (context.request.method === "POST") {
    return onRequestPost(context);
  }
  return methodNotAllowed("POST");
}
