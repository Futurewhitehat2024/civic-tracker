import { requireOwnId, requireUser } from "../_lib/auth.js";
import { PRODUCTION_FLAGS, alertsEnabled } from "../_lib/flags.js";
import { json, methodNotAllowed } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";

export async function onRequestGet(context) {
  if (!alertsEnabled()) {
    return json({ error: "alerts are off", flags: PRODUCTION_FLAGS }, 404);
  }
  const url = new URL(context.request.url);
  try {
    const { token, user } = await requireUser(context);
    const subscriberId = String(url.searchParams.get("subscriber_id") || user.id).trim();
    requireOwnId(user.id, subscriberId);
    const rows = await supabaseRest(
      context.env,
      `/rest/v1/rules?subscriber_id=eq.${encodeURIComponent(subscriberId)}&select=*`,
      { token, schema: "alerts" },
    );
    return json({
      flags: PRODUCTION_FLAGS,
      rules: Array.isArray(rows) ? rows[0] || null : rows,
    });
  } catch (error) {
    return json({ error: error.message }, error.status || 502);
  }
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet(context);
  }
  return methodNotAllowed("GET");
}
