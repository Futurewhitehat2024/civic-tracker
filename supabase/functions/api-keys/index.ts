import { withSupabase } from "npm:@supabase/server@1";

export default {
  fetch: withSupabase({ auth: "user" }, async (req, ctx) => {
    const body = await req.json().catch(() => ({}));
    if (body.action === "issue") {
      const { data, error } = await ctx.supabase.rpc("issue_api_key", {
        p_label: body.label,
        p_tier: body.tier,
      });
      return rpcResult(data, error);
    }
    if (body.action === "revoke") {
      const { error } = await ctx.supabase.rpc("revoke_api_key", { p_id: body.id });
      return rpcResult({ revoked: true }, error);
    }
    return Response.json({ error: "unknown action" }, { status: 400 });
  }),
};

function rpcResult(data: unknown, error: { message?: string; code?: string } | null): Response {
  if (!error) {
    return Response.json(data);
  }
  const message = error.message ?? "request failed";
  const status = message.endsWith("is off") ? 404 : error.code === "42501" ? 403 : 400;
  return Response.json({ error: message }, { status });
}
