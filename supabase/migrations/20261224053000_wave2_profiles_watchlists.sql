-- Wave 2 account, watchlist, saved-search, and alert-preference schema.
-- Safe to run more than once. Do not apply this from the app.
-- Applying it is a separate review step against the hosted project.
-- Live SMS delivery stays off until an SMS provider is approved.
-- Email dispatch uses a free-tier webhook hook when EMAIL_WEBHOOK_URL is set.

create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text not null default 'Reader',
  email text,
  plan text not null default 'free',
  tier text not null default 'free',
  age_18_confirmed boolean not null default false,
  local_jurisdiction text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint profiles_plan check (plan in ('free', 'pro', 'business')),
  constraint profiles_tier check (tier in ('free', 'pro', 'business')),
  constraint profiles_adult check (age_18_confirmed)
);

create table if not exists public.watchlists (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  kind text not null,
  target_id text not null,
  label text not null,
  jurisdiction text,
  created_at timestamptz not null default now(),
  constraint watchlists_kind check (
    kind in ('rulemaking', 'award', 'bill', 'deadline', 'county', 'feed', 'search')
  ),
  constraint watchlists_unique unique (user_id, kind, target_id)
);

create table if not exists public.saved_searches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  name text not null,
  query text not null,
  filters jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  constraint saved_searches_query check (char_length(btrim(query)) >= 2)
);

create table if not exists public.alert_preferences (
  user_id uuid primary key references auth.users (id) on delete cascade,
  email_enabled boolean not null default false,
  sms_enabled boolean not null default false,
  sms_phone text,
  webhook_url text,
  cadence text not null default 'daily',
  rulemaking boolean not null default true,
  awards boolean not null default true,
  bills boolean not null default true,
  deadlines boolean not null default true,
  counties boolean not null default true,
  updated_at timestamptz not null default now(),
  constraint alert_preferences_cadence check (cadence in ('instant', 'daily', 'weekly', 'off'))
);

create table if not exists public.alert_dispatch_queue (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  channel text not null,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'queued',
  created_at timestamptz not null default now(),
  constraint alert_dispatch_channel check (channel in ('email', 'sms', 'webhook')),
  constraint alert_dispatch_status check (status in ('queued', 'held', 'sent', 'refused'))
);

create table if not exists public.workspaces (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users (id) on delete cascade,
  name text not null,
  created_at timestamptz not null default now()
);

create table if not exists public.workspace_members (
  workspace_id uuid not null references public.workspaces (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role text not null default 'member',
  created_at timestamptz not null default now(),
  primary key (workspace_id, user_id),
  constraint workspace_members_role check (role in ('owner', 'member'))
);

create table if not exists public.plan_limits (
  id text primary key,
  history_days integer,
  state_local_feeds integer,
  saved_searches integer not null,
  watchlist_sync boolean not null,
  email_alerts boolean not null,
  sms_alerts boolean not null,
  bulk_export boolean not null,
  webhook_alerts boolean not null,
  seats integer not null,
  constraint plan_limits_id check (id in ('free', 'pro', 'business')),
  constraint plan_limits_searches check (saved_searches >= 0),
  constraint plan_limits_seats check (seats > 0)
);

insert into public.plan_limits (
  id, history_days, state_local_feeds, saved_searches, watchlist_sync,
  email_alerts, sms_alerts, bulk_export, webhook_alerts, seats
) values
  ('free', 30, 1, 3, false, false, false, false, false, 1),
  ('pro', 365, null, 25, true, true, false, false, false, 1),
  ('business', null, null, 100, true, true, false, true, true, 10)
on conflict (id) do update set
  history_days = excluded.history_days,
  state_local_feeds = excluded.state_local_feeds,
  saved_searches = excluded.saved_searches,
  watchlist_sync = excluded.watchlist_sync,
  email_alerts = excluded.email_alerts,
  sms_alerts = excluded.sms_alerts,
  bulk_export = excluded.bulk_export,
  webhook_alerts = excluded.webhook_alerts,
  seats = excluded.seats;

create or replace function public.protect_profile_plan()
returns trigger
language plpgsql
as $$
begin
  if tg_op = 'UPDATE'
     and (new.plan is distinct from old.plan or new.tier is distinct from old.tier)
     and coalesce(auth.role(), '') <> 'service_role' then
    raise exception 'plan changes require a service role';
  end if;
  new.tier := new.plan;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists profiles_protect_plan on public.profiles;
create trigger profiles_protect_plan
before insert or update on public.profiles
for each row
execute function public.protect_profile_plan();

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (
    id, display_name, email, plan, tier, age_18_confirmed
  ) values (
    new.id,
    coalesce(nullif(new.raw_user_meta_data->>'display_name', ''), 'Reader'),
    new.email,
    'free',
    'free',
    coalesce((new.raw_user_meta_data->>'age_18_confirmed')::boolean, false)
  )
  on conflict (id) do nothing;

  insert into public.alert_preferences (user_id)
  values (new.id)
  on conflict (user_id) do nothing;

  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row
execute function public.handle_new_user();

create or replace function public.enforce_saved_search_limit()
returns trigger
language plpgsql
as $$
declare
  allowed integer;
  used integer;
  current_plan text;
begin
  select plan into current_plan from public.profiles where id = new.user_id;
  select saved_searches into allowed
  from public.plan_limits
  where id = coalesce(current_plan, 'free');
  if allowed is null then
    raise exception 'saved search limit is not configured';
  end if;
  select count(*) into used from public.saved_searches where user_id = new.user_id;
  if used >= allowed then
    raise exception 'saved search limit reached';
  end if;
  return new;
end;
$$;

drop trigger if exists saved_searches_within_plan on public.saved_searches;
create trigger saved_searches_within_plan
before insert on public.saved_searches
for each row
execute function public.enforce_saved_search_limit();

alter table public.profiles enable row level security;
alter table public.watchlists enable row level security;
alter table public.saved_searches enable row level security;
alter table public.alert_preferences enable row level security;
alter table public.alert_dispatch_queue enable row level security;
alter table public.workspaces enable row level security;
alter table public.workspace_members enable row level security;
alter table public.plan_limits enable row level security;

drop policy if exists profiles_own_select on public.profiles;
create policy profiles_own_select on public.profiles
  for select to authenticated
  using (id = (select auth.uid()));

drop policy if exists profiles_own_insert on public.profiles;
create policy profiles_own_insert on public.profiles
  for insert to authenticated
  with check (id = (select auth.uid()) and plan = 'free' and tier = 'free' and age_18_confirmed);

drop policy if exists profiles_own_update on public.profiles;
create policy profiles_own_update on public.profiles
  for update to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

drop policy if exists watchlists_own on public.watchlists;
create policy watchlists_own on public.watchlists
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists saved_searches_own on public.saved_searches;
create policy saved_searches_own on public.saved_searches
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists alert_preferences_own on public.alert_preferences;
create policy alert_preferences_own on public.alert_preferences
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists alert_dispatch_own_select on public.alert_dispatch_queue;
create policy alert_dispatch_own_select on public.alert_dispatch_queue
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists workspaces_member_select on public.workspaces;
create policy workspaces_member_select on public.workspaces
  for select to authenticated
  using (
    owner_id = (select auth.uid())
    or exists (
      select 1 from public.workspace_members as member
      where member.workspace_id = workspaces.id
        and member.user_id = (select auth.uid())
    )
  );

drop policy if exists workspaces_owner_write on public.workspaces;
create policy workspaces_owner_write on public.workspaces
  for all to authenticated
  using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));

drop policy if exists workspace_members_own on public.workspace_members;
create policy workspace_members_own on public.workspace_members
  for select to authenticated
  using (
    user_id = (select auth.uid())
    or exists (
      select 1 from public.workspaces as space
      where space.id = workspace_members.workspace_id
        and space.owner_id = (select auth.uid())
    )
  );

drop policy if exists plan_limits_read on public.plan_limits;
create policy plan_limits_read on public.plan_limits
  for select to authenticated, anon
  using (true);

grant select, insert, update on public.profiles to authenticated;
grant select, insert, update, delete on public.watchlists to authenticated;
grant select, insert, update, delete on public.saved_searches to authenticated;
grant select, insert, update on public.alert_preferences to authenticated;
grant select on public.alert_dispatch_queue to authenticated;
grant select, insert, update, delete on public.workspaces to authenticated;
grant select on public.workspace_members to authenticated;
grant select on public.plan_limits to authenticated, anon;

revoke all on public.alert_dispatch_queue from anon;
