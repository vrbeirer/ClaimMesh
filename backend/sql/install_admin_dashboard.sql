-- Run as the project database owner. Do not expose the claimmesh_admin schema through the Data API.
begin;

create schema if not exists claimmesh_admin;
revoke all on schema claimmesh_admin from public, anon, authenticated;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'claimmesh_dashboard') then
    create role claimmesh_dashboard nologin;
  end if;
end $$;

create or replace view claimmesh_admin.accounts as
select id, email, created_at, last_sign_in_at, email_confirmed_at
from auth.users
where deleted_at is null and not is_anonymous;

-- Only expose the fields needed to report actual login events.
create or replace view claimmesh_admin.sign_ins as
select audit.id, users.id as account_id, audit.created_at,
       nullif(audit.payload->'traits'->>'provider', '') as provider
from auth.audit_log_entries audit
join claimmesh_admin.accounts users on users.id = case
  when audit.payload->>'actor_id' ~* '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
  then (audit.payload->>'actor_id')::uuid
end
where audit.payload->>'action' = 'login';

create table if not exists claimmesh_admin.check_events (
  id uuid primary key default gen_random_uuid(),
  account_id uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  surface text not null check (surface in ('web', 'extension')),
  input_kind text not null check (input_kind in ('linkedin', 'twitter', 'paste')),
  outcome text not null check (outcome in ('completed', 'partial', 'failed', 'timeout', 'canceled'))
);
alter table claimmesh_admin.check_events enable row level security;
drop policy if exists dashboard_checks_read on claimmesh_admin.check_events;
create policy dashboard_checks_read on claimmesh_admin.check_events for select to claimmesh_dashboard using (true);
drop policy if exists dashboard_checks_record on claimmesh_admin.check_events;
create policy dashboard_checks_record on claimmesh_admin.check_events for insert to claimmesh_dashboard with check (true);
create index if not exists check_events_created on claimmesh_admin.check_events (created_at);
create index if not exists check_events_account_created on claimmesh_admin.check_events (account_id, created_at desc);

create table if not exists claimmesh_admin.setup (
  singleton boolean primary key default true check (singleton),
  check_tracking_since timestamptz not null default now()
);
insert into claimmesh_admin.setup (singleton) values (true) on conflict do nothing;
alter table claimmesh_admin.setup enable row level security;
drop policy if exists dashboard_setup_read on claimmesh_admin.setup;
create policy dashboard_setup_read on claimmesh_admin.setup for select to claimmesh_dashboard using (true);

revoke all on all tables in schema claimmesh_admin from public, anon, authenticated, claimmesh_dashboard;
grant usage on schema claimmesh_admin to claimmesh_dashboard;
grant select on claimmesh_admin.accounts, claimmesh_admin.sign_ins, claimmesh_admin.check_events, claimmesh_admin.setup to claimmesh_dashboard;
grant insert (account_id, surface, input_kind, outcome) on claimmesh_admin.check_events to claimmesh_dashboard;

commit;
