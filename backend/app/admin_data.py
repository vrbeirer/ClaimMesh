import logging
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


logger = logging.getLogger(__name__)
PAGE_SIZE = 25


def page_of(rows):
    return {'rows': rows[:PAGE_SIZE], 'has_more': len(rows) > PAGE_SIZE}


class DashboardData:
    def __init__(self, connection_string):
        # Reject a broad database credential and require certificate verification.
        settings = psycopg.conninfo.conninfo_to_dict(connection_string)
        if settings.get('user', '').split('.')[0] != 'claimmesh_dashboard' or settings.get('sslmode') != 'verify-full':
            raise ValueError('Use the dedicated claimmesh_dashboard role and sslmode=verify-full.')
        if settings.get('host', '').endswith('.pooler.supabase.com') and settings.get('sslrootcert') == 'system':
            settings['sslrootcert'] = str(Path(__file__).with_name('certs') / 'supabase-prod-ca-2021.crt')
        self.connection_string = psycopg.conninfo.make_conninfo(**settings)

    @contextmanager
    def connect(self):
        with psycopg.connect(self.connection_string, connect_timeout=4, row_factory=dict_row) as connection:
            connection.execute("SET LOCAL statement_timeout = '5s'")
            yield connection

    def overview(self, since, search, page):
        with self.connect() as connection:
            summary = connection.execute('''
                select (select count(*) from claimmesh_admin.accounts) as accounts,
                       (select count(*) from claimmesh_admin.sign_ins) as all_sign_ins,
                       (select min(created_at) from claimmesh_admin.sign_ins) as earliest_sign_in,
                       (select check_tracking_since from claimmesh_admin.setup) as check_tracking_since,
                       count(*) as sign_ins, count(distinct account_id) as signed_in_accounts
                from claimmesh_admin.sign_ins
                where created_at >= coalesce(%s, '-infinity'::timestamptz)
            ''', (since,)).fetchone()
            activity = connection.execute('''
                select surface, input_kind, outcome, count(*) as checks
                from claimmesh_admin.check_events
                where created_at >= coalesce(%s, '-infinity'::timestamptz)
                group by surface, input_kind, outcome order by surface, input_kind, outcome
            ''', (since,)).fetchall()
            daily_activity = connection.execute('''
                with bounds as (
                    select greatest(%s, date_trunc('day', now(), 'UTC') - interval '29 days') as starts_at,
                           (now() at time zone 'UTC')::date as today
                ), events as (
                    select (created_at at time zone 'UTC')::date as day, count(*) as sign_ins, 0 as checks
                    from claimmesh_admin.sign_ins, bounds
                    where created_at >= starts_at group by 1
                    union all
                    select (created_at at time zone 'UTC')::date, 0, count(*)
                    from claimmesh_admin.check_events, bounds
                    where created_at >= starts_at group by 1
                )
                select days.day::date as date, coalesce(sum(sign_ins), 0)::int as sign_ins,
                       coalesce(sum(checks), 0)::int as checks
                from bounds cross join lateral generate_series(
                    (starts_at at time zone 'UTC')::date, today, '1 day'::interval
                ) days(day) left join events on events.day = days.day::date
                group by days.day order by days.day
            ''', (since,)).fetchall()
            engagement = connection.execute('''
                select count(*) as checking_accounts, count(*) filter (where check_days >= 2) as returning_accounts
                from (
                    select account_id, count(distinct (created_at at time zone 'UTC')::date) as check_days
                    from claimmesh_admin.check_events
                    where account_id is not null and created_at >= coalesce(%s, '-infinity'::timestamptz)
                    group by account_id
                ) account_activity
            ''', (since,)).fetchone()
            accounts = connection.execute('''
                with selected as (
                    select id, email, created_at, last_sign_in_at, email_confirmed_at
                    from claimmesh_admin.accounts
                    where strpos(lower(coalesce(email, '')), lower(%s)) > 0 or %s = ''
                    order by last_sign_in_at desc nulls last, created_at desc, id
                    limit %s offset %s
                ), sign_ins as (
                    select logs.account_id, count(*) as all_sign_ins,
                           count(*) filter (where logs.created_at >= coalesce(%s, '-infinity'::timestamptz)) as sign_ins
                    from claimmesh_admin.sign_ins logs join selected on selected.id = logs.account_id
                    group by logs.account_id
                ), checks as (
                    select events.account_id, count(*) as checks,
                           max(events.created_at) as last_check_at
                    from claimmesh_admin.check_events events join selected on selected.id = events.account_id
                    where events.created_at >= coalesce(%s, '-infinity'::timestamptz)
                    group by events.account_id
                )
                select selected.*, coalesce(sign_ins.all_sign_ins, 0) as all_sign_ins,
                       coalesce(sign_ins.sign_ins, 0) as sign_ins, coalesce(checks.checks, 0) as checks,
                       checks.last_check_at
                from selected left join sign_ins on sign_ins.account_id = selected.id
                              left join checks on checks.account_id = selected.id
                order by last_sign_in_at desc nulls last, created_at desc, id
            ''', (search, search, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE, since, since)).fetchall()
        return {'summary': {**summary, **engagement}, 'activity': activity,
                'daily_activity': daily_activity, 'accounts': page_of(accounts)}

    def timeline(self, account, page):
        with self.connect() as connection:
            user = connection.execute('select email from claimmesh_admin.accounts where id = %s', (account,)).fetchone()
            if user is None:
                return None
            rows = connection.execute('''
                select created_at, provider from claimmesh_admin.sign_ins
                where account_id = %s order by created_at desc, id desc limit %s offset %s
            ''', (account, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
        return {'email': user['email'], **page_of(rows)}

    def record_check(self, account, surface, input_kind, outcome):
        try:
            with self.connect() as connection:
                connection.execute('''
                    insert into claimmesh_admin.check_events (account_id, surface, input_kind, outcome)
                    values (%s, %s, %s, %s)
                ''', (account, surface, input_kind, outcome))
        except psycopg.Error as exc:
            logger.warning('Could not record check activity error_type=%s', type(exc).__name__)
