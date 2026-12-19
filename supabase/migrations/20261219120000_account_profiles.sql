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

create table if not exists public.terms_documents (
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  primary key (document_id, version)
);

create table if not exists public.terms_acceptances (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references auth.users (id) on delete cascade,
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  accepted_at timestamptz not null default now()
);

create table if not exists public.terms_acceptance_receipts (
  id uuid primary key default gen_random_uuid(),
  document_id text not null,
  version text not null,
  body_sha256 text not null,
  accepted_at timestamptz not null
);

create or replace function public.keep_terms_receipt()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.terms_acceptance_receipts (
    document_id, version, body_sha256, accepted_at
  ) values (
    old.document_id, old.version, old.body_sha256, old.accepted_at
  );
  return old;
end;
$$;

revoke all on function public.keep_terms_receipt() from public, anon, authenticated;

drop trigger if exists terms_acceptance_receipt on public.terms_acceptances;
create trigger terms_acceptance_receipt
before delete on public.terms_acceptances
for each row
execute function public.keep_terms_receipt();

alter table public.account_profiles enable row level security;
alter table public.account_entitlements enable row level security;
alter table public.terms_documents enable row level security;
alter table public.terms_acceptances enable row level security;
alter table public.terms_acceptance_receipts enable row level security;

revoke all on public.account_profiles from anon, authenticated;
revoke all on public.account_entitlements from anon, authenticated;
revoke all on public.terms_documents from anon, authenticated;
revoke all on public.terms_acceptances from anon, authenticated;
revoke all on public.terms_acceptance_receipts from anon, authenticated;

drop policy if exists account_profiles_own on public.account_profiles;
drop policy if exists account_profiles_read on public.account_profiles;
create policy account_profiles_read on public.account_profiles
  for select to authenticated
  using (id = (select auth.uid()));

drop policy if exists account_profiles_insert on public.account_profiles;
create policy account_profiles_insert on public.account_profiles
  for insert to authenticated
  with check (id = (select auth.uid()) and age_band = 'adult');

drop policy if exists account_entitlements_own on public.account_entitlements;
drop policy if exists account_entitlements_read on public.account_entitlements;
create policy account_entitlements_read on public.account_entitlements
  for select to authenticated
  using (account_id = (select auth.uid()));

drop policy if exists account_entitlements_public on public.account_entitlements;
create policy account_entitlements_public on public.account_entitlements
  for insert to authenticated
  with check (account_id = (select auth.uid()) and tier = 'public');

drop policy if exists terms_documents_read on public.terms_documents;
create policy terms_documents_read on public.terms_documents
  for select to authenticated
  using (true);

drop policy if exists terms_acceptances_own on public.terms_acceptances;
create policy terms_acceptances_own on public.terms_acceptances
  for select to authenticated
  using (account_id = (select auth.uid()));

drop policy if exists terms_acceptances_insert on public.terms_acceptances;
create policy terms_acceptances_insert on public.terms_acceptances
  for insert to authenticated
  with check (
    account_id = (select auth.uid())
    and exists (
      select 1
      from public.terms_documents as published
      where published.document_id = terms_acceptances.document_id
        and published.version = terms_acceptances.version
        and published.body_sha256 = terms_acceptances.body_sha256
    )
  );

grant select, insert on public.account_profiles to authenticated;
grant select, insert on public.account_entitlements to authenticated;
grant select on public.terms_documents to authenticated;
grant select, insert on public.terms_acceptances to authenticated;
