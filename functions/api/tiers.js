import { json, methodNotAllowed } from "../_lib/http.js";
import { publicTier } from "../_lib/tiers.js";

export function onRequestGet() {
  return json({ tier: publicTier() });
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet();
  }
  return methodNotAllowed("GET");
}
