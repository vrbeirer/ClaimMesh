import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders

from app.admin_credentials import parse_password_hash, password_matches
from app.admin_data import DashboardData
from app.work_budget import WorkBudget


logger = logging.getLogger(__name__)
COOKIE = '__Secure-claimmesh-admin'
SESSION_SECONDS = 2 * 60 * 60
MAX_SESSIONS = 16
ASSETS = Path(__file__).with_name('admin_ui')


class AdminResponseHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        if scope['type'] != 'http' or (path != '/admin' and not path.startswith('/admin/')):
            return await self.app(scope, receive, send)

        async def send_private(message):
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                headers['Cache-Control'] = 'private, no-store'
                headers['Referrer-Policy'] = 'no-referrer'
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['X-Robots-Tag'] = 'noindex, nofollow'
                headers['Content-Security-Policy'] = (
                    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
                )
            await send(message)

        return await self.app(scope, receive, send_private)


def configure_admin(app, hosted_origin):
    password_hash = os.getenv('CLAIMMESH_ADMIN_PASSWORD_HASH')
    database_url = os.getenv('CLAIMMESH_ADMIN_DATABASE_URL')
    if not password_hash or not database_url:
        return None

    try:
        verifier = parse_password_hash(password_hash)
        data = DashboardData(database_url)
    except (ValueError, psycopg.Error):
        logger.warning('Admin dashboard disabled because its configuration is invalid.')
        return None
    budget = WorkBudget(concurrent=1, per_minute=10)
    lock = Lock()
    sessions = {}
    app.add_middleware(AdminResponseHeaders)

    def require_origin(request):
        origin = hosted_origin or f'{request.url.scheme}://{request.url.netloc}'
        if request.headers.get('origin') != origin:
            raise HTTPException(403, 'This action must come from the dashboard.')

    def require_session(request):
        token = request.cookies.get(COOKIE, '')
        with lock:
            remaining = sessions.get(token, 0) - monotonic()
            if remaining > 0:
                return remaining
            sessions.pop(token, None)
        raise HTTPException(401, 'Enter the dashboard password to continue.')

    def authenticate(password):
        with budget.slot():
            return password_matches(password, verifier)

    @app.get('/admin', include_in_schema=False)
    def dashboard():
        return FileResponse(ASSETS / 'index.html')

    async def read_json(request):
        if request.headers.get('content-type', '').split(';', 1)[0] != 'application/json':
            raise HTTPException(415, 'Use JSON for dashboard requests.')
        try:
            body = await request.json()
        except (ValueError, UnicodeError):
            raise HTTPException(400, 'Invalid dashboard request.') from None
        if not isinstance(body, dict):
            raise HTTPException(400, 'Invalid dashboard request.')
        return body

    @app.post('/admin/session', status_code=204, include_in_schema=False)
    async def sign_in(request: Request):
        require_origin(request)
        password = (await read_json(request)).get('password')
        if not isinstance(password, str) or not 16 <= len(password) <= 256:
            raise HTTPException(401, 'Incorrect dashboard password.')
        try:
            password.encode('utf-8')
        except UnicodeError:
            raise HTTPException(400, 'Invalid sign-in request.') from None
        if not await run_in_threadpool(authenticate, password):
            raise HTTPException(401, 'Incorrect dashboard password.')
        token = secrets.token_urlsafe(32)
        with lock:
            now = monotonic()
            for expired in [key for key, until in sessions.items() if until <= now]:
                del sessions[expired]
            sessions.pop(request.cookies.get(COOKIE, ''), None)
            if len(sessions) == MAX_SESSIONS:
                del sessions[next(iter(sessions))]
            sessions[token] = now + SESSION_SECONDS
        response = Response(status_code=204)
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, path='/admin',
                            secure=True, httponly=True, samesite='strict')
        return response

    @app.delete('/admin/session', status_code=204, include_in_schema=False)
    def sign_out(request: Request):
        require_origin(request)
        with lock:
            sessions.pop(request.cookies.get(COOKIE, ''), None)
        response = Response(status_code=204)
        response.delete_cookie(COOKIE, path='/admin', secure=True, httponly=True, samesite='strict')
        return response

    @app.post('/admin/data', include_in_schema=False)
    async def overview(request: Request, period: Literal['7', '30', '90', 'all'] = '30',
                       page: int = Query(default=1, ge=1, le=10000)):
        require_origin(request)
        remaining = require_session(request)
        search = (await read_json(request)).get('search', '')
        if not isinstance(search, str) or len(search) > 254 or '\0' in search:
            raise HTTPException(400, 'Invalid email search.')
        try:
            search.encode('utf-8')
        except UnicodeError:
            raise HTTPException(400, 'Invalid email search.') from None
        since = None if period == 'all' else datetime.now(timezone.utc) - timedelta(days=int(period))
        try:
            result = await run_in_threadpool(data.overview, since, search.strip(), page)
            return {**result, 'session_seconds': max(0, int(remaining))}
        except psycopg.Error as exc:
            logger.warning('Admin dashboard data unavailable error_type=%s', type(exc).__name__)
            raise HTTPException(503, 'Dashboard data is temporarily unavailable.') from None

    @app.post('/admin/sign-ins', include_in_schema=False)
    async def timeline(request: Request, page: int = Query(default=1, ge=1, le=10000)):
        require_origin(request)
        require_session(request)
        account = (await read_json(request)).get('account')
        try:
            account_id = UUID(account) if isinstance(account, str) and len(account) == 36 else None
        except ValueError:
            account_id = None
        if account_id is None:
            raise HTTPException(400, 'Invalid account identifier.')
        try:
            result = await run_in_threadpool(data.timeline, account_id, page)
        except psycopg.Error as exc:
            logger.warning('Admin sign-in history unavailable error_type=%s', type(exc).__name__)
            raise HTTPException(503, 'Sign-in history is temporarily unavailable.') from None
        if result is None:
            raise HTTPException(404, 'Account unavailable.')
        return result

    app.mount('/admin/assets', StaticFiles(directory=ASSETS), name='admin_assets')
    return data
