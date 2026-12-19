-- Follow-up alert schema for project wtxnczjtsmxriwystrtg.
-- Safe to run more than once. Do not apply this from the app.
-- Applying it is a separate review step. Email and SMS sends stay off.
-- subscriber id is the signed-in account id.

create schema if not exists alerts;

create table if not exists alerts.tier_limits (
  id text primary key,
  min_age integer not null,
  max_follows integer not null,
  max_saved_searches integer not null,
  requests_per_day integer not null,
  constraint tier_limits_adult check (min_age >= 18),
  constraint tier_limits_follows check (max_follows > 0),
  constraint tier_limits_searches check (max_saved_searches >= 0),
  constraint tier_limits_requests check (requests_per_day > 0)
);

insert into alerts.tier_limits (
  id,
  min_age,
  max_follows,
  max_saved_searches,
  requests_per_day
) values ('public', 18, 25, 5, 100)
on conflict (id) do update set
  min_age = excluded.min_age,
  max_follows = excluded.max_follows,
  max_saved_searches = excluded.max_saved_searches,
  requests_per_day = excluded.requests_per_day;

create or replace view alerts.accounts
with (security_invoker = true) as
select
  id,
  age_18_confirmed,
  age_confirmed_at,
  timezone,
  created_at
from alerts.subscribers;

alter table alerts.follows
  drop constraint if exists follows_address_has_no_street;

alter table alerts.follows
  add constraint follows_address_has_no_street check (
    kind <> 'address_radius'
    or (
      target_id = 'saved-location'
      and label = 'Saved location'
      and latitude is not null
      and longitude is not null
      and radius_miles is not null
    )
  );

create or replace function alerts.enforce_follow_limit()
returns trigger
language plpgsql
as $$
declare
  allowed integer;
  used integer;
begin
  select max_follows into allowed
  from alerts.tier_limits
  where id = 'public';
  if allowed is null then
    raise exception 'follow limit is not configured';
  end if;
  select count(*) into used
  from alerts.follows
  where subscriber_id = new.subscriber_id;
  if used >= allowed then
    raise exception 'follow limit reached';
  end if;
  return new;
end;
$$;

drop trigger if exists follows_within_tier on alerts.follows;
create trigger follows_within_tier
before insert on alerts.follows
for each row
execute function alerts.enforce_follow_limit();

alter table alerts.tier_limits enable row level security;

drop policy if exists subscribers_own on alerts.subscribers;
create policy subscribers_own on alerts.subscribers
  for all to authenticated
  using (id = auth.uid())
  with check (id = auth.uid());

drop policy if exists follows_own on alerts.follows;
create policy follows_own on alerts.follows
  for all to authenticated
  using (subscriber_id = auth.uid())
  with check (subscriber_id = auth.uid());

drop policy if exists rules_own on alerts.rules;
create policy rules_own on alerts.rules
  for all to authenticated
  using (subscriber_id = auth.uid())
  with check (subscriber_id = auth.uid());

drop policy if exists tier_limits_read on alerts.tier_limits;
create policy tier_limits_read on alerts.tier_limits
  for select to authenticated
  using (true);

grant usage on schema alerts to authenticated;
grant select, insert, update on alerts.subscribers to authenticated;
grant select, insert, update, delete on alerts.follows to authenticated;
grant select, insert, update on alerts.rules to authenticated;
grant select on alerts.tier_limits to authenticated;
grant select on alerts.accounts to authenticated;

revoke all on alerts.consent_log from authenticated, anon;
revoke all on alerts.sms_sends from authenticated, anon;
revoke all on alerts.digest_state from authenticated, anon;
revoke all on alerts.feed_snapshots from authenticated, anon;
revoke all on alerts.unsubscribe_tokens from authenticated, anon;
