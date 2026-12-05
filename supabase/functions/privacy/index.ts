import { withSupabase } from "npm:@supabase/server@1";

export default {
  fetch: withSupabase({ auth: "user" }, async (req, ctx) => {
    const body = await req.json().catch(() => ({}));
    if (body.action === "export") {
      const { data, error } = await ctx.supabase.rpc("export_my_data");
      return rpcResult(data, error);
    }
    if (body.action === "delete") {
      const { error } = await ctx.supabase.rpc("delete_my_data");
      if (error) {
        return rpcResult(null, error);
      }
      const url = Deno.env.get("SUPABASE_URL");
      const anon = Deno.env.get("SUPABASE_ANON_KEY");
      const authorization = req.headers.get("Authorization");
      if (!url || !anon || !authorization) {
        return Response.json({ error: "account deletion is not configured" }, { status: 503 });
      }
      const removed = await fetch(`${url}/auth/v1/user`, {
        method: "DELETE",
        headers: { apikey: anon, Authorization: authorization },
      });
      if (!removed.ok) {
        return Response.json({ error: "account data was removed; sign-in record remains" }, { status: 502 });
      }
      return Response.json({ deleted: true });
    }
    return Response.json({ error: "unknown action" }, { status: 400 });
  }),
};

function rpcResult(data: unknown, error: { message?: string; code?: string } | null): Response {
  if (!error) {
    return Response.json(data ?? {});
  }
  const message = error.message ?? "request failed";
  const status = message.endsWith("is off") ? 404 : error.code === "42501" ? 403 : 400;
  return Response.json({ error: message }, { status });
}
