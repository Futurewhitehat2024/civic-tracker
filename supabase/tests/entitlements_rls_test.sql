begin;
create extension if not exists pgtap with schema extensions;
set search_path to public, extensions;
select extensions.plan(15);

insert into auth.users (id, email)
values
  ('11111111-1111-1111-1111-111111111111', 'alice@example.com'),
  ('22222222-2222-2222-2222-222222222222', 'bob@example.com');

insert into public.profiles (
  id, email_ciphertext, email_blind_index, phone_ciphertext, birth_ciphertext, age_years, age_band
)
values
  (
    '11111111-1111-1111-1111-111111111111',
    'cipher-alice',
    'index-alice',
    null,
    'cipher-birth-alice',
    30,
    'adult'
  ),
  (
    '22222222-2222-2222-2222-222222222222',
    'cipher-bob',
    'index-bob',
    null,
    'cipher-birth-bob',
    40,
    'adult'
  );

insert into public.entitlements (
  account_id, tier, datasets, counties, all_counties, history_days,
  requests_per_day, burst_per_minute, export_rows, saved_searches, watchlists, api_keys, min_age
)
values
  (
    '11111111-1111-1111-1111-111111111111',
    'public',
    array['federal'],
    array[]::text[],
    false,
    14,
    2,
    5,
    0,
    5,
    0,
    0,
    18
  ),
  (
    '22222222-2222-2222-2222-222222222222',
    'legal',
    array['federal', 'archive', 'legal', 'fec_aggregates'],
    array[]::text[],
    true,
    null,
    1,
    5,
    10,
    5,
    1,
    1,
    18
  );

insert into public.archive_documents (
  id, dataset, county, record_date, title, body, source, source_url, as_of, kind, subject_kind, level
)
values
  (
    'old-federal',
    'federal',
    null,
    current_date - 40,
    'Old federal item',
    'An older federal item.',
    'Congress.gov',
    'https://www.congress.gov/old',
    now(),
    'record',
    'institution',
    'record'
  ),
  (
    'fec-total',
    'fec_aggregates',
    'Miami-Dade',
    current_date - 40,
    'Cycle total',
    'Aggregate receipts were 10.',
    'FEC',
    'https://www.fec.gov/data/',
    now(),
    'record',
    'aggregate',
    'aggregate'
  );

select throws_ok(
  $$insert into public.archive_documents (
      id, dataset, record_date, title, body, source, source_url, as_of, kind, subject_kind, level
    ) values (
      'donor', 'fec_donors', current_date, 'Donor', 'Ada', 'FEC', 'https://www.fec.gov/', now(),
      'record', 'aggregate', 'aggregate'
    )$$,
  '23514',
  null,
  'individual donor rows are rejected'
);

select throws_ok(
  $$insert into public.archive_documents (
      id, dataset, record_date, title, body, source, source_url, as_of, kind, subject_kind,
      person_name, level
    ) values (
      'private', 'archive', current_date, 'Person', 'A private person', 'Clerk', 'https://example.com/p',
      now(), 'record', 'institution', 'Private Person', 'record'
    )$$,
  '23514',
  null,
  'a private person cannot be indexed'
);

select ok(
  (select bool_and(enabled = false) from public.feature_flags),
  'production flags are off'
);

set local role anon;
select throws_ok(
  $$select id from public.profiles$$,
  '42501',
  null,
  'anon cannot read profiles'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
  $$select age_band from public.profiles$$,
  array['adult'],
  'alice reads her own age band'
);

select throws_ok(
  $$select email_ciphertext from public.profiles$$,
  '42501',
  null,
  'alice cannot read ciphertext columns directly'
);

select is_empty(
  $$select id from public.archive_documents where id = 'old-federal'$$,
  'a 14-day grant hides an older federal row'
);

select throws_ok(
  $$insert into public.entitlements (
      account_id, tier, datasets, requests_per_day, burst_per_minute, export_rows,
      saved_searches, watchlists, api_keys, min_age
    ) values (
      '11111111-1111-1111-1111-111111111111', 'legal', array['legal'], 1, 1, 1, 1, 1, 1, 18
    )$$,
  '42501',
  null,
  'alice cannot grant herself a tier'
);

select throws_ok(
  $$select public.issue_api_key('main', 'legal')$$,
  'P0001',
  'api_keys is off',
  'api keys stay off'
);

select throws_ok(
  $$select public.export_my_data()$$,
  'P0001',
  'privacy_self_serve is off',
  'export stays off'
);

set local request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';
select results_eq(
  $$select id from public.archive_documents where id = 'fec-total'$$,
  array['fec-total'],
  'a full-history legal grant can read an aggregate total'
);

select is_empty(
  $$select tier from public.entitlements where account_id = '11111111-1111-1111-1111-111111111111'$$,
  'bob cannot read alice entitlements'
);

reset role;
update public.feature_flags set enabled = true where name = 'api_keys';
set local role authenticated;
set local request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';

create temp table issued_secret (secret text);
insert into issued_secret (secret)
select public.issue_api_key('desk', 'legal') ->> 'secret';

select ok(
  (select secret is not null and secret <> '' from issued_secret),
  'bob receives a key secret once when the flag is on in this test'
);

select results_eq(
  $$select public.consume_rate((select secret from issued_secret)) ->> 'allowed'$$,
  array['true'],
  'the first request inside the daily limit is allowed'
);

select results_eq(
  $$select public.consume_rate((select secret from issued_secret)) ->> 'allowed'$$,
  array['false'],
  'the next request is over the daily cap'
);

select * from finish();
rollback;
