import { PRODUCTION_FLAGS } from "../_lib/flags.js";
import { json, methodNotAllowed } from "../_lib/http.js";
import { supabaseHealth } from "../_lib/supabase.js";
import { catalog } from "../_lib/tiers.js";

export async function onRequestGet(context) {
  const store = await supabaseHealth(context.env);
  return json({
    ok: true,
    service: "govwatcher",
    hosting: "cloudflare-pages",
    wave: 11,
    supabase: store,
    flags: PRODUCTION_FLAGS,
    plans: Object.keys(catalog()),
    email_delivery: "free-tier",
    sms_delivery: "requires-approved-provider",
  });
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet(context);
  }
  return methodNotAllowed("GET");
}
