const PROJECT_REF = "wtxnczjtsmxriwystrtg";

export function supabaseConfig(env) {
  const url = String(env.SUPABASE_URL || "").replace(/\/$/, "");
  const anonKey = String(env.SUPABASE_ANON_KEY || "");
  return {
    url,
    anonKey,
    configured: Boolean(url && anonKey),
    projectRef: PROJECT_REF,
    matchesProject: url.includes(PROJECT_REF),
  };
}

export async function supabaseAuth(env, path, { method = "POST", body, token } = {}) {
  const config = supabaseConfig(env);
  if (!config.configured) {
    const error = new Error("account store is not configured");
    error.status = 503;
    throw error;
  }
  const headers = {
    apikey: config.anonKey,
    Authorization: `Bearer ${token || config.anonKey}`,
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  const response = await fetch(`${config.url}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { message: text };
    }
  }
  if (!response.ok) {
    const error = new Error(
      payload && (payload.error_description || payload.msg || payload.message)
        ? String(payload.error_description || payload.msg || payload.message)
        : "account store request failed",
    );
    error.status = response.status === 400 || response.status === 422 ? 400 : 401;
    error.details = payload;
    throw error;
  }
  return payload;
}

export async function supabaseRest(env, path, { method = "GET", body, token, schema } = {}) {
  const config = supabaseConfig(env);
  if (!config.configured) {
    const error = new Error("account store is not configured");
    error.status = 503;
    throw error;
  }
  const headers = {
    apikey: config.anonKey,
    Authorization: `Bearer ${token || config.anonKey}`,
    Accept: "application/json",
  };
  if (schema) {
    headers["Accept-Profile"] = schema;
    headers["Content-Profile"] = schema;
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    headers.Prefer = "return=representation";
  }
  const response = await fetch(`${config.url}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { message: text };
    }
  }
  if (!response.ok) {
    const error = new Error(
      response.status === 401 || response.status === 403 || response.status === 404
        ? "account store is not available"
        : "account store request failed",
    );
    if (response.status === 400) {
      error.status = 400;
    } else if (response.status === 401 || response.status === 403) {
      error.status = 401;
    } else if (response.status === 404) {
      error.status = 503;
    } else if (response.status === 409) {
      error.status = 409;
    } else {
      error.status = 502;
    }
    error.details = payload;
    throw error;
  }
  return payload;
}

export async function supabaseHealth(env) {
  const config = supabaseConfig(env);
  if (!config.configured) {
    return { configured: false, reachable: false, project: PROJECT_REF };
  }
  try {
    const response = await fetch(`${config.url}/auth/v1/health`, {
      headers: { apikey: config.anonKey },
    });
    return {
      configured: true,
      reachable: response.ok,
      project: PROJECT_REF,
      matches_project: config.matchesProject,
    };
  } catch {
    return {
      configured: true,
      reachable: false,
      project: PROJECT_REF,
      matches_project: config.matchesProject,
    };
  }
}
