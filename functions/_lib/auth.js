import { bearerToken } from "./http.js";
import { supabaseRest } from "./supabase.js";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function isUuid(value) {
  return UUID.test(String(value || ""));
}

export async function requireUser(context) {
  const token = bearerToken(context.request);
  if (!token) {
    const error = new Error("sign in required");
    error.status = 401;
    throw error;
  }
  const user = await supabaseRest(context.env, "/auth/v1/user", { token });
  if (!user || !isUuid(user.id)) {
    const error = new Error("sign in required");
    error.status = 401;
    throw error;
  }
  return { token, user };
}

export function requireOwnId(userId, subscriberId) {
  if (!isUuid(subscriberId)) {
    const error = new Error("subscriber id must be a UUID");
    error.status = 400;
    throw error;
  }
  if (subscriberId !== userId) {
    const error = new Error("subscriber id does not match the signed-in account");
    error.status = 403;
    throw error;
  }
}
