import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from time import time
from urllib.parse import urlsplit
from uuid import UUID

import requests
from fastapi import HTTPException


@lru_cache(maxsize=1)
def disposable_domains():
    path = Path(__file__).with_name('disposable_email_domains.txt')
    return frozenset(line.strip() for line in path.read_text(encoding='utf-8').splitlines()
                     if line.strip() and not line.startswith('#'))


class BetaAccess:
    def __init__(self, database: Path, auth_origin: str, publishable_key: str, hourly_limit: int):
        self.database = database
        self.auth_origin = auth_origin.rstrip('/')
        self.publishable_key = publishable_key
        self.hourly_limit = hourly_limit
        if hourly_limit < 1:
            raise ValueError('Set a positive hourly limit for the extension beta.')
        if auth_origin or publishable_key:
            origin = urlsplit(self.auth_origin)
            if (origin.scheme != 'https' or not origin.hostname or origin.username is not None
                    or origin.path or origin.query or origin.fragment or not publishable_key.startswith('sb_publishable_')):
                raise ValueError('Set the Supabase HTTPS origin and its publishable key for the extension beta.')

    def require_enabled(self):
        if not self.auth_origin:
            raise HTTPException(503, 'Extension beta sign-in is currently unavailable.')

    def require_permanent_email(self, email: str):
        self.require_enabled()
        domain = email.strip().rpartition('@')[2].lower().rstrip('.')
        try:
            domain = domain.encode('idna').decode('ascii')
        except UnicodeError:
            domain = ''
        if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+', domain) or '@' not in email or email.startswith('@'):
            raise HTTPException(422, 'Enter a valid email address.')
        labels = domain.split('.')
        domains = disposable_domains()
        if any('.'.join(labels[index:]) in domains for index in range(len(labels) - 1)):
            raise HTTPException(403, 'Use a permanent email address. Disposable email addresses cannot access ClaimMesh.')

    def initialize(self):
        if not self.auth_origin:
            return
        disposable_domains()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database)) as db:
            db.execute('''CREATE TABLE IF NOT EXISTS beta_account_usage (
                account TEXT PRIMARY KEY, hour INTEGER NOT NULL, checks INTEGER NOT NULL
            )''')

    def verified_account(self, authorization: str | None):
        self.require_enabled()
        sign_in = 'Sign in to ClaimMesh from the extension popup to check a post.'
        if (not authorization or len(authorization) > 8192
                or not re.fullmatch(r'Bearer [A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2}', authorization)):
            raise HTTPException(401, sign_in)
        try:
            result = requests.get(f'{self.auth_origin}/auth/v1/user', timeout=5, allow_redirects=False,
                                  headers={'apikey': self.publishable_key, 'Authorization': authorization})
            if result.status_code in (400, 401, 403, 404):
                raise HTTPException(401, sign_in)
            if result.status_code != 200:
                raise ValueError('Unexpected authentication status')
            user = result.json()
            if not isinstance(user, dict):
                raise ValueError('Invalid authentication response')
        except (requests.RequestException, ValueError):
            raise HTTPException(503, 'Could not verify your sign-in. Try again shortly.') from None

        email = user.get('email')
        if not isinstance(email, str) or not user.get('email_confirmed_at') or user.get('is_anonymous'):
            raise HTTPException(403, 'Verify your email address before checking a post.')
        self.require_permanent_email(email)
        try:
            return str(UUID(user['id']))
        except (KeyError, TypeError, ValueError, AttributeError):
            raise HTTPException(401, sign_in) from None

    def consume(self, authorization: str | None):
        account = self.verified_account(authorization)
        with closing(sqlite3.connect(self.database)) as db, db:
            now = int(time())
            hour, seconds = divmod(now, 3600)
            accepted = db.execute('''
                INSERT INTO beta_account_usage (account, hour, checks) VALUES (?, ?, 1)
                ON CONFLICT (account) DO UPDATE SET
                    hour = excluded.hour,
                    checks = CASE WHEN beta_account_usage.hour < excluded.hour THEN 1 ELSE beta_account_usage.checks + 1 END
                WHERE beta_account_usage.hour < excluded.hour
                    OR (beta_account_usage.hour = excluded.hour AND beta_account_usage.checks < ?)
            ''', (account, hour, self.hourly_limit)).rowcount
        if not accepted:
            raise HTTPException(429, 'Your extension check limit is reached. Try again after the hour resets.',
                                headers={'Retry-After': str(3600 - seconds)})
        return account
