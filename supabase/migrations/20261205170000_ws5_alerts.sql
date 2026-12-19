-- Alert storage for Supabase project wtxnczjtsmxriwystrtg
-- (https://wtxnczjtsmxriwystrtg.supabase.co).
-- WS-4 owns accounts and the browser client. subscriber_id is that account id.
-- Do not put API keys in this file. Applying it is a separate step.
-- Email and SMS vendors are not chosen. Send functions refuse.

create schema if not exists alerts;

create table if not exists alerts.subscribers (
  id uuid primary key,
  age_18_confirmed boolean not null,
  age_confirmed_at timestamptz not null,
  timezone text not null default 'America/New_York',
  created_at timestamptz not null default now(),
  constraint subscribers_are_adults check (age_18_confirmed)
);

create table if not exists alerts.follows (
  id uuid primary key default gen_random_uuid(),
  subscriber_id uuid not null references alerts.subscribers (id),
  kind text not null,
  target_id text not null,
  label text not null,
  latitude double precision,
  longitude double precision,
  radius_miles double precision,
  created_at timestamptz not null default now(),
  constraint follows_kind check (
    kind in (
      'official',
      'bill',
      'topic',
      'agency',
      'company',
      'county',
      'address_radius',
      'deadline',
      'forecast',
      'source'
    )
  ),
  constraint follows_unique unique (subscriber_id, kind, target_id)
);

create table if not exists alerts.rules (
  subscriber_id uuid primary key references alerts.subscribers (id),
  cadence text not null default 'off',
  email_enabled boolean not null default false,
  sms_enabled boolean not null default false,
  push_enabled boolean not null default false,
  notify_staleness boolean not null default true,
  updated_at timestamptz not null default now(),
  constraint rules_cadence check (cadence in ('instant', 'daily', 'weekly', 'off'))
);

create table if not exists alerts.consent_log (
  id uuid primary key default gen_random_uuid(),
  subscriber_id uuid not null references alerts.subscribers (id),
  channel text not null,
  phone_e164 text,
  email text,
  wording text not null,
  checked boolean not null,
  ip inet,
  consented_at timestamptz not null,
  status text not null,
  confirmed_at timestamptz,
  stopped_at timestamptz,
  constraint consent_checked check (checked),
  constraint consent_channel check (channel in ('sms', 'email')),
  constraint consent_status check (
    status in ('pending', 'confirmed', 'stopped', 'unsubscribed')
  ),
  constraint sms_consent_recorded check (
    channel <> 'sms'
    or (
      phone_e164 is not null
      and ip is not null
      and btrim(wording) <> ''
    )
  ),
  constraint confirmed_has_timestamp check (
    status <> 'confirmed' or confirmed_at is not null
  )
);

create table if not exists alerts.sms_sends (
  id uuid primary key default gen_random_uuid(),
  subscriber_id uuid not null references alerts.subscribers (id),
  sent_at timestamptz not null,
  purpose text not null,
  constraint sms_purpose check (purpose in ('alert', 'confirmation'))
);

create table if not exists alerts.digest_state (
  id uuid primary key default gen_random_uuid(),
  subscriber_id uuid not null references alerts.subscribers (id),
  cadence text not null,
  period_start timestamptz not null,
  period_end timestamptz not null,
  title text not null,
  items jsonb not null,
  notices jsonb not null default '[]'::jsonb,
  delivery_status text not null default 'held',
  created_at timestamptz not null default now(),
  constraint digest_not_sent check (delivery_status in ('held', 'suppressed', 'deferred')),
  constraint digest_once unique (subscriber_id, cadence, period_end)
);

create table if not exists alerts.feed_snapshots (
  id uuid primary key default gen_random_uuid(),
  feed text not null,
  body jsonb not null,
  stored_at timestamptz not null default now(),
  constraint snapshot_feed check (feed in ('federal', 'status'))
);

create table if not exists alerts.unsubscribe_tokens (
  token_hash text primary key,
  subscriber_id uuid not null references alerts.subscribers (id),
  created_at timestamptz not null default now(),
  used_at timestamptz
);

alter table alerts.subscribers enable row level security;
alter table alerts.follows enable row level security;
alter table alerts.rules enable row level security;
alter table alerts.consent_log enable row level security;
alter table alerts.sms_sends enable row level security;
alter table alerts.digest_state enable row level security;
alter table alerts.feed_snapshots enable row level security;
alter table alerts.unsubscribe_tokens enable row level security;

revoke all on schema alerts from anon, authenticated;
grant usage on schema alerts to service_role;
grant all on all tables in schema alerts to service_role;

create or replace function alerts.sms_window_open(at timestamptz, recipient_zone text)
returns boolean
language plpgsql
stable
as $$
declare
  eastern timestamp;
  local_time timestamp;
begin
  eastern := at at time zone 'America/New_York';
  local_time := at at time zone recipient_zone;
  return eastern::time >= time '08:00'
    and eastern::time < time '20:00'
    and local_time::time >= time '08:00'
    and local_time::time < time '20:00';
end;
$$;

create or replace function alerts.sms_under_cap(subscriber uuid, at timestamptz)
returns boolean
language sql
stable
as $$
  select (
    select count(*)
    from alerts.sms_sends
    where subscriber_id = subscriber
      and sent_at > at - interval '24 hours'
      and sent_at <= at
  ) < 3;
$$;

create or replace function alerts.record_sms_send(
  subscriber uuid,
  at timestamptz,
  purpose text
)
returns void
language plpgsql
as $$
begin
  raise exception 'sms sends are off';
end;
$$;

create or replace function alerts.record_email_send(subscriber uuid)
returns void
language plpgsql
as $$
begin
  raise exception 'email sends are off';
end;
$$;

create or replace function alerts.save_feed_snapshot(feed_name text, payload jsonb)
returns void
language plpgsql
as $$
begin
  if feed_name not in ('federal', 'status') then
    raise exception 'unsupported feed';
  end if;
  insert into alerts.feed_snapshots (feed, body) values (feed_name, payload);
end;
$$;

create or replace function alerts.record_held_digest(
  subscriber uuid,
  digest_cadence text,
  period_start timestamptz,
  period_end timestamptz,
  digest_title text,
  digest_items jsonb,
  digest_notices jsonb
)
returns void
language plpgsql
as $$
begin
  insert into alerts.digest_state (
    subscriber_id,
    cadence,
    period_start,
    period_end,
    title,
    items,
    notices,
    delivery_status
  ) values (
    subscriber,
    digest_cadence,
    period_start,
    period_end,
    digest_title,
    digest_items,
    coalesce(digest_notices, '[]'::jsonb),
    'held'
  )
  on conflict (subscriber_id, cadence, period_end) do nothing;
end;
$$;

create or replace function alerts.run_scheduled_digests()
returns integer
language plpgsql
as $$
begin
  return 0;
end;
$$;

create or replace function public.save_feed_snapshot(feed_name text, payload jsonb)
returns void
language sql
security definer
set search_path = alerts, public
as $$
  select alerts.save_feed_snapshot(feed_name, payload);
$$;

create or replace function public.run_scheduled_digests()
returns integer
language sql
security definer
set search_path = alerts, public
as $$
  select alerts.run_scheduled_digests();
$$;

revoke all on function public.save_feed_snapshot(text, jsonb) from public, anon, authenticated;
revoke all on function public.run_scheduled_digests() from public, anon, authenticated;
grant execute on function public.save_feed_snapshot(text, jsonb) to service_role;
grant execute on function public.run_scheduled_digests() to service_role;

do $$
begin
  if exists (select 1 from pg_available_extensions where name = 'pg_cron') then
    create extension if not exists pg_cron;
    if not exists (
      select 1 from cron.job where jobname = 'alerts-build-digests'
    ) then
      perform cron.schedule(
        'alerts-build-digests',
        '15 * * * *',
        'select alerts.run_scheduled_digests()'
      );
    end if;
  end if;
end;
$$;
