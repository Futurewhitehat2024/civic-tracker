-- Account, entitlement, and API schema. Apply with the Supabase CLI.
-- Production flags are inserted off. This file does not connect to a hosted project.

create extension if not exists pgcrypto with schema extensions;

create table public.feature_flags (
  name text primary key,
  enabled boolean not null default false
);

insert into public.feature_flags (name, enabled)
values
  ('accounts', false),
  ('archive_search', false),
  ('saved_searches', false),
  ('watchlists', false),
  ('api_keys', false),
  ('bulk_export', false),
  ('billing', false),
  ('privacy_self_serve', false);

alter table public.feature_flags enable row level security;
alter table public.feature_flags force row level security;

create function public.feature_enabled(p_name text)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(
    (select enabled from public.feature_flags where name = p_name),
    false
  );
$$;

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email_ciphertext text not null,
  email_blind_index text not null unique,
  phone_ciphertext text,
  birth_ciphertext text not null,
  age_years integer not null check (age_years >= 18 and age_years <= 120),
  age_band text not null check (age_band = 'adult'),
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;
alter table public.profiles force row level security;

create table public.entitlements (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.profiles (id) on delete cascade,
  tier text not null check (tier in ('public', 'x_creator', 'investing', 'legal')),
  datasets text[] not null,
  counties text[] not null default '{}',
  all_counties boolean not null default false,
  history_days integer,
  requests_per_day integer not null,
  burst_per_minute integer not null,
  export_rows integer not null,
  saved_searches integer not null,
  watchlists integer not null,
  api_keys integer not null,
  min_age integer not null check (min_age >= 18),
  created_at timestamptz not null default now(),
  unique (account_id, tier),
  constraint entitlements_no_blocked_dataset check (
    not (
      'fec_donors' = any (datasets)
      or 'fec_individuals' = any (datasets)
      or 'pacer' = any (datasets)
    )
  )
);

alter table public.entitlements enable row level security;
alter table public.entitlements force row level security;

create index entitlements_account_idx on public.entitlements (account_id);

create table public.archive_documents (
  id text primary key,
  dataset text not null,
  county text,
  record_date date not null,
  title text not null,
  body text not null,
  source text not null,
  source_url text not null,
  as_of timestamptz not null,
  kind text not null check (kind in ('record', 'stated_plan')),
  subject_kind text not null check (
    subject_kind in ('official', 'candidate', 'institution', 'aggregate')
  ),
  person_name text,
  ai_written boolean not null default false,
  disclaimer text,
  level text not null default 'record' check (level in ('record', 'aggregate')),
  search tsvector generated always as (
    to_tsvector('english', coalesce(title, '') || ' ' || coalesce(body, ''))
  ) stored,
  constraint archive_person_is_public_role check (
    person_name is null or subject_kind in ('official', 'candidate')
  ),
  constraint archive_aggregate_has_no_person check (
    subject_kind <> 'aggregate' or (person_name is null and level = 'aggregate')
  ),
  constraint archive_fec_is_aggregate check (
    dataset <> 'fec_aggregates'
    or (level = 'aggregate' and person_name is null and subject_kind = 'aggregate')
  ),
  constraint archive_permits_are_aggregate check (
    dataset <> 'permits' or (level = 'aggregate' and person_name is null)
  ),
  constraint archive_advice_line check (
    dataset not in ('investing', 'legal')
    or disclaimer = 'Not legal or financial advice.'
  ),
  constraint archive_no_blocked_dataset check (
    dataset not in ('fec_donors', 'fec_individuals', 'pacer')
  )
);

alter table public.archive_documents enable row level security;
alter table public.archive_documents force row level security;

create index archive_documents_search_idx on public.archive_documents using gin (search);

create function public.can_read_document(
  p_dataset text,
  p_county text,
  p_record_date date
)
returns boolean
language sql
stable
security invoker
set search_path = public
as $$
  select exists (
    select 1
    from public.entitlements as grant_row
    join public.profiles as profile on profile.id = grant_row.account_id
    where grant_row.account_id = (select auth.uid())
      and profile.age_band = 'adult'
      and grant_row.min_age <= profile.age_years
      and p_dataset = any (grant_row.datasets)
      and (
        grant_row.history_days is null
        or p_record_date >= (current_date - grant_row.history_days)
      )
      and (
        grant_row.all_counties
        or p_county is null
        or p_county = any (grant_row.counties)
      )
  );
$$;

create policy profiles_select_own on public.profiles
for select to authenticated
using (id = (select auth.uid()));

create policy profiles_insert_own on public.profiles
for insert to authenticated
with check (id = (select auth.uid()) and age_years >= 18 and age_band = 'adult');

create policy entitlements_select_own on public.entitlements
for select to authenticated
using (account_id = (select auth.uid()));

create policy archive_select on public.archive_documents
for select to authenticated
using (public.can_read_document(dataset, county, record_date));

grant select (id, age_band, age_years, created_at) on public.profiles to authenticated;
grant insert (
  id,
  email_ciphertext,
  email_blind_index,
  phone_ciphertext,
  birth_ciphertext,
  age_years,
  age_band
) on public.profiles to authenticated;
grant select on public.entitlements to authenticated;
grant select on public.archive_documents to authenticated;

create table public.api_keys (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.profiles (id) on delete cascade,
  label text not null,
  tier text not null,
  prefix text not null,
  secret_hash text not null unique,
  created_at timestamptz not null default now(),
  revoked_at timestamptz
);

alter table public.api_keys enable row level security;
alter table public.api_keys force row level security;

create policy api_keys_select_own on public.api_keys
for select to authenticated
using (account_id = (select auth.uid()));

grant select (id, account_id, label, tier, prefix, created_at, revoked_at)
  on public.api_keys to authenticated;

create table public.rate_limit_windows (
  key_hash text not null,
  window_kind text not null check (window_kind in ('day', 'minute')),
  window_start timestamptz not null,
  hits integer not null,
  primary key (key_hash, window_kind, window_start)
);

alter table public.rate_limit_windows enable row level security;
alter table public.rate_limit_windows force row level security;

create table public.saved_searches (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.profiles (id) on delete cascade,
  name text not null,
  query text not null,
  dataset text,
  county text,
  created_at timestamptz not null default now(),
  constraint saved_searches_no_blocked_dataset check (
    dataset is null or dataset not in ('fec_donors', 'fec_individuals', 'pacer')
  )
);

alter table public.saved_searches enable row level security;
alter table public.saved_searches force row level security;

create policy saved_searches_own on public.saved_searches
for all to authenticated
using (account_id = (select auth.uid()))
with check (
  account_id = (select auth.uid())
  and public.feature_enabled('saved_searches')
);

grant select, insert, delete on public.saved_searches to authenticated;

create table public.terms_acceptances (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.profiles (id) on delete cascade,
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  accepted_at timestamptz not null,
  ip inet,
  user_agent text
);

create table public.terms_acceptance_receipts (
  id uuid primary key,
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  accepted_at timestamptz not null
);

alter table public.terms_acceptances enable row level security;
alter table public.terms_acceptance_receipts enable row level security;
alter table public.terms_acceptances force row level security;
alter table public.terms_acceptance_receipts force row level security;

create function public.issue_api_key(p_label text, p_tier text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  uid uuid := auth.uid();
  grant_row public.entitlements%rowtype;
  active_count integer;
  raw text;
  key_id uuid;
begin
  if uid is null then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if not public.feature_enabled('api_keys') then
    raise exception 'api_keys is off' using errcode = 'P0001';
  end if;
  if p_tier not in ('x_creator', 'investing', 'legal') then
    raise exception 'tier is not granted' using errcode = '42501';
  end if;
  select * into grant_row
  from public.entitlements
  where account_id = uid and tier = p_tier;
  if not found then
    raise exception 'tier is not granted' using errcode = '42501';
  end if;
  select count(*) into active_count
  from public.api_keys
  where account_id = uid and revoked_at is null;
  if active_count >= grant_row.api_keys then
    raise exception 'api key limit reached' using errcode = '42501';
  end if;
  raw := 'gw_' || encode(extensions.gen_random_bytes(32), 'hex');
  insert into public.api_keys (account_id, label, tier, prefix, secret_hash)
  values (
    uid,
    p_label,
    p_tier,
    left(raw, 11),
    encode(extensions.digest(raw, 'sha256'), 'hex')
  )
  returning id into key_id;
  return jsonb_build_object(
    'id', key_id,
    'prefix', left(raw, 11),
    'secret', raw,
    'tier', p_tier
  );
end;
$$;

create function public.revoke_api_key(p_id uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if not public.feature_enabled('api_keys') then
    raise exception 'api_keys is off' using errcode = 'P0001';
  end if;
  update public.api_keys
  set revoked_at = now()
  where id = p_id and account_id = uid and revoked_at is null;
end;
$$;

create function public.consume_rate(p_secret text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  uid uuid;
  hashed text := encode(extensions.digest(p_secret, 'sha256'), 'hex');
  daily_limit integer;
  burst_limit integer;
  day_start timestamptz := date_trunc('day', now());
  minute_start timestamptz := date_trunc('minute', now());
  day_hits integer := 0;
  minute_hits integer := 0;
begin
  if not public.feature_enabled('api_keys') then
    raise exception 'api_keys is off' using errcode = 'P0001';
  end if;
  select keys.account_id, grant_row.requests_per_day, grant_row.burst_per_minute
    into uid, daily_limit, burst_limit
  from public.api_keys as keys
  join public.entitlements as grant_row
    on grant_row.account_id = keys.account_id and grant_row.tier = keys.tier
  where keys.secret_hash = hashed and keys.revoked_at is null;
  if uid is null then
    raise exception 'api key is not valid' using errcode = '42501';
  end if;
  select hits into day_hits
  from public.rate_limit_windows
  where key_hash = hashed and window_kind = 'day' and window_start = day_start;
  select hits into minute_hits
  from public.rate_limit_windows
  where key_hash = hashed and window_kind = 'minute' and window_start = minute_start;
  day_hits := coalesce(day_hits, 0);
  minute_hits := coalesce(minute_hits, 0);
  if day_hits >= daily_limit or minute_hits >= burst_limit then
    return jsonb_build_object('allowed', false, 'remaining_today', greatest(daily_limit - day_hits, 0));
  end if;
  insert into public.rate_limit_windows (key_hash, window_kind, window_start, hits)
  values (hashed, 'day', day_start, 1)
  on conflict (key_hash, window_kind, window_start)
  do update set hits = public.rate_limit_windows.hits + 1;
  insert into public.rate_limit_windows (key_hash, window_kind, window_start, hits)
  values (hashed, 'minute', minute_start, 1)
  on conflict (key_hash, window_kind, window_start)
  do update set hits = public.rate_limit_windows.hits + 1;
  return jsonb_build_object('allowed', true, 'remaining_today', daily_limit - day_hits - 1);
end;
$$;

create function public.export_my_data()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if not public.feature_enabled('privacy_self_serve') then
    raise exception 'privacy_self_serve is off' using errcode = 'P0001';
  end if;
  return jsonb_build_object(
    'profile', (
      select to_jsonb(profile_row)
      from (
        select id, email_ciphertext, phone_ciphertext, birth_ciphertext, age_band
        from public.profiles
        where id = uid
      ) as profile_row
    ),
    'tiers', (
      select coalesce(jsonb_agg(tier), '[]'::jsonb)
      from public.entitlements
      where account_id = uid
    )
  );
end;
$$;

create function public.delete_my_data()
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if not public.feature_enabled('privacy_self_serve') then
    raise exception 'privacy_self_serve is off' using errcode = 'P0001';
  end if;
  insert into public.terms_acceptance_receipts (id, document_id, version, body_sha256, accepted_at)
  select id, document_id, version, body_sha256, accepted_at
  from public.terms_acceptances
  where account_id = uid
  on conflict (id) do nothing;
  delete from public.terms_acceptances where account_id = uid;
  delete from public.profiles where id = uid;
end;
$$;

revoke all on function public.feature_enabled(text) from public;
revoke all on function public.can_read_document(text, text, date) from public;
revoke all on function public.issue_api_key(text, text) from public;
revoke all on function public.revoke_api_key(uuid) from public;
revoke all on function public.consume_rate(text) from public;
revoke all on function public.export_my_data() from public;
revoke all on function public.delete_my_data() from public;

grant usage on schema auth to anon, authenticated;
grant execute on function auth.uid() to anon, authenticated;

grant execute on function public.feature_enabled(text) to authenticated;
grant execute on function public.can_read_document(text, text, date) to authenticated;
grant execute on function public.issue_api_key(text, text) to authenticated;
grant execute on function public.revoke_api_key(uuid) to authenticated;
grant execute on function public.consume_rate(text) to authenticated;
grant execute on function public.export_my_data() to authenticated;
grant execute on function public.delete_my_data() to authenticated;
