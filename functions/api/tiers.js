import { json, methodNotAllowed } from "../_lib/http.js";
import { catalog, publicTier } from "../_lib/tiers.js";

export function onRequestGet() {
  return json({ tier: publicTier(), plans: catalog() });
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet();
  }
  return methodNotAllowed("GET");
}
