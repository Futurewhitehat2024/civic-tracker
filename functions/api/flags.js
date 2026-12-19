import { PRODUCTION_FLAGS } from "../_lib/flags.js";
import { json, methodNotAllowed } from "../_lib/http.js";

export function onRequestGet() {
  return json({ flags: PRODUCTION_FLAGS });
}

export function onRequest(context) {
  if (context.request.method === "GET") {
    return onRequestGet();
  }
  return methodNotAllowed("GET");
}
