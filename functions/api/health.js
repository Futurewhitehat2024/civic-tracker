import { PRODUCTION_FLAGS } from "../_lib/flags.js";
import { json, methodNotAllowed } from "../_lib/http.js";
import { supabaseHealth } from "../_lib/supabase.js";

export async function onRequestGet(context) {
  const store = await supabaseHealth(context.env);
  return json({
    ok: true,
    service: "govwatcher",
    hosting: "cloudflare-pages",
    supabase: store,
    flags: PRODUCTION_FLAGS,
  });
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet(context);
  }
  return methodNotAllowed("GET");
}
