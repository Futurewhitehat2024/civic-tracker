import { withSupabase } from "npm:@supabase/server@1";

export default {
  fetch: withSupabase({ auth: "publishable" }, async (req, ctx) => {
    const body = await req.json().catch(() => ({}));
    const { data, error } = await ctx.supabase.rpc("consume_rate", { p_secret: body.secret });
    if (error) {
      const message = error.message ?? "request failed";
      const status = message.endsWith("is off") ? 404 : 400;
      return Response.json({ error: message }, { status });
    }
    return Response.json(data);
  }),
};
