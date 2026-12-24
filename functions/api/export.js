import { requireUser } from "../_lib/auth.js";
import { json, methodNotAllowed } from "../_lib/http.js";
import { supabaseRest } from "../_lib/supabase.js";
import { allowsFeature, planById } from "../_lib/tiers.js";

const FEEDS = {
  awards: "/data/awards.json",
  federal: "/data/federal-recent.json",
  counties: "/data/counties.json",
  deadlines: "/data/deadlines.json",
};

function toCsv(items) {
  const rows = Array.isArray(items) ? items : [];
  if (!rows.length) {
    return "id,title,date,source\n";
  }
  const keys = ["id", "title", "date", "source", "kind", "identifier", "url"];
  const escape = (value) => `"${String(value == null ? "" : value).replace(/"/g, '""')}"`;
  return [keys.join(",")]
    .concat(rows.map((row) => keys.map((key) => escape(row[key])).join(",")))
    .join("\n");
}

export async function onRequestGet(context) {
  try {
    const { token, user } = await requireUser(context);
    const profiles = await supabaseRest(
      context.env,
      `/rest/v1/profiles?id=eq.${encodeURIComponent(user.id)}&select=plan`,
      { token },
    );
    const profile = Array.isArray(profiles) ? profiles[0] : profiles;
    const plan = planById(profile && profile.plan);
    if (!allowsFeature(plan.id, "bulk_export")) {
      return json({ error: "bulk export starts on the Business plan", plan: plan.id }, 403);
    }
    const url = new URL(context.request.url);
    const feed = String(url.searchParams.get("feed") || "awards");
    const format = String(url.searchParams.get("format") || "json").toLowerCase();
    const path = FEEDS[feed];
    if (!path) {
      return json({ error: "unknown export feed" }, 400);
    }
    const origin = new URL(context.request.url).origin;
    const response = await fetch(origin + path);
    const payload = response.ok ? await response.json() : { items: [] };
    const items = Array.isArray(payload.items) ? payload.items.slice(0, plan.export_rows) : [];
    if (format === "csv") {
      return new Response(toCsv(items), {
        status: 200,
        headers: {
          "Content-Type": "text/csv; charset=utf-8",
          "Content-Disposition": `attachment; filename="${feed}.csv"`,
          "Cache-Control": "no-store",
        },
      });
    }
    return json({ feed, format: "json", count: items.length, items });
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
