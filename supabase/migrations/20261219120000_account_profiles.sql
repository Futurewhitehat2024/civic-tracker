-- Account profiles and data-based tiers for the hosted project.
-- Do not apply this from the app. Applying it is a separate review step.
-- Account flags stay off until that review.

create table if not exists public.account_profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email_ciphertext text not null,
  email_blind_index text not null,
  phone_ciphertext text,
  birth_ciphertext text not null,
  age_band text not null check (age_band = 'adult'),
  created_at timestamptz not null default now()
);

create table if not exists public.account_entitlements (
  account_id uuid not null references auth.users (id) on delete cascade,
  tier text not null check (tier in ('public', 'x_creator', 'investing', 'legal')),
  primary key (account_id, tier)
);

create table if not exists public.terms_acceptances (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references auth.users (id) on delete cascade,
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  accepted_at timestamptz not null default now()
);

alter table public.account_profiles enable row level security;
alter table public.account_entitlements enable row level security;
alter table public.terms_acceptances enable row level security;

drop policy if exists account_profiles_own on public.account_profiles;
create policy account_profiles_own on public.account_profiles
  for all to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

drop policy if exists account_entitlements_own on public.account_entitlements;
create policy account_entitlements_own on public.account_entitlements
  for all to authenticated
  using (account_id = (select auth.uid()))
  with check (account_id = (select auth.uid()));

drop policy if exists terms_acceptances_own on public.terms_acceptances;
create policy terms_acceptances_own on public.terms_acceptances
  for all to authenticated
  using (account_id = (select auth.uid()))
  with check (account_id = (select auth.uid()));

grant select, insert, update, delete on public.account_profiles to authenticated;
grant select, insert, update, delete on public.account_entitlements to authenticated;
grant select, insert on public.terms_acceptances to authenticated;
