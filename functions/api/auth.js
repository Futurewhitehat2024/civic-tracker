import { json, methodNotAllowed, readJson } from "../_lib/http.js";
import { supabaseAuth, supabaseConfig } from "../_lib/supabase.js";

function requireAdult(payload) {
  if (payload.age_18_confirmed !== true) {
    const error = new Error("Signup requires confirmation that the person is 18 or older.");
    error.status = 400;
    throw error;
  }
}

function sessionPayload(payload) {
  const user = payload.user || payload;
  return {
    access_token: payload.access_token || null,
    refresh_token: payload.refresh_token || null,
    user: user && user.id ? { id: user.id, email: user.email || null } : null,
  };
}

export async function onRequestGet(context) {
  const config = supabaseConfig(context.env);
  return json({
    configured: config.configured,
    project: config.projectRef,
    fallback: config.configured ? "hosted" : "browser-local",
  });
}

export async function onRequestPost(context) {
  try {
    const payload = await readJson(context.request);
    const action = String(payload.action || "signin").trim().toLowerCase();
    if (action === "signup") {
      requireAdult(payload);
      const email = String(payload.email || "").trim();
      const password = String(payload.password || "");
      if (!email || password.length < 8) {
        return json({ error: "email and a password of at least 8 characters are required" }, 400);
      }
      const created = await supabaseAuth(context.env, "/auth/v1/signup", {
        body: {
          email,
          password,
          data: {
            display_name: String(payload.display_name || "Reader").trim() || "Reader",
            age_18_confirmed: true,
          },
        },
      });
      return json(sessionPayload(created), 201);
    }
    if (action === "signin") {
      const email = String(payload.email || "").trim();
      const password = String(payload.password || "");
      if (!email || !password) {
        return json({ error: "email and password are required" }, 400);
      }
      const session = await supabaseAuth(context.env, "/auth/v1/token?grant_type=password", {
        body: { email, password },
      });
      return json(sessionPayload(session));
    }
    return json({ error: "unknown auth action" }, 400);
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
