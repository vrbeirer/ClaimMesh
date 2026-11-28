from unittest.mock import Mock, call
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import admin
from app.admin_credentials import derive_password
from app.admin_data import DashboardData


ORIGIN = 'https://claimmesh.example'
PASSWORD = 'synthetic-admin-password'
ACCOUNT = '00000000-0000-0000-0000-000000000001'


@pytest.fixture(scope='module')
def stored_password():
    salt = bytes.fromhex('01' * 16)
    return f'scrypt${salt.hex()}${derive_password(PASSWORD, salt).hex()}'


@pytest.fixture
def dashboard(monkeypatch, stored_password):
    monkeypatch.setenv('CLAIMMESH_ADMIN_PASSWORD_HASH', stored_password)
    monkeypatch.setenv('CLAIMMESH_ADMIN_DATABASE_URL', 'unused test DSN')
    data = Mock(spec=DashboardData)
    data.overview.return_value = {'accounts': {'rows': [{'email': 'private@example.org'}]}}
    data.timeline.return_value = {'rows': [{'created_at': '2026-01-01T12:34:56Z'}]}
    monkeypatch.setattr(admin, 'DashboardData', lambda _: data)
    app = FastAPI()
    admin.configure_admin(app, ORIGIN)
    with TestClient(app, base_url=ORIGIN) as client:
        yield client, data


def test_dashboard_disabled_without_password_configuration(monkeypatch):
    monkeypatch.delenv('CLAIMMESH_ADMIN_PASSWORD_HASH', raising=False)
    monkeypatch.delenv('CLAIMMESH_ADMIN_DATABASE_URL', raising=False)
    app = FastAPI()
    assert admin.configure_admin(app, None) is None
    with TestClient(app) as client:
        assert client.get('/admin').status_code == 404


def test_private_reads_require_password_and_same_origin(dashboard):
    client, data = dashboard
    headers = {'Origin': ORIGIN}
    assert client.get('/admin').status_code == 200
    assert client.post('/admin/data', headers={**headers, 'Authorization': 'Bearer regular-user'}, json={}).status_code == 401
    assert client.post('/admin/sign-ins', json={'account': ACCOUNT}).status_code == 403
    invalid = client.post('/admin/session', headers=headers, json={'password': 'different-synthetic-password'})
    assert invalid.status_code == 401
    assert invalid.headers['cache-control'] == 'private, no-store'
    data.overview.assert_not_called()
    data.timeline.assert_not_called()

    login = client.post('/admin/session', headers=headers, json={'password': PASSWORD})
    assert login.status_code == 204
    assert all(attribute in login.headers['set-cookie'] for attribute in ('HttpOnly', 'Secure', 'SameSite=strict', 'Path=/admin'))
    assert client.post('/admin/data', headers={'Origin': 'https://other.example'}, json={}).status_code == 403
    result = client.post('/admin/data?period=all&page=2', headers=headers, json={'search': 'private@example.org'})
    assert result.status_code == 200 and result.json()['accounts']['rows'][0]['email'] == 'private@example.org'
    assert result.headers['cache-control'] == 'private, no-store'
    assert "frame-ancestors 'none'" in result.headers['content-security-policy']
    data.overview.assert_called_once_with(None, 'private@example.org', 2)
    history = client.post('/admin/sign-ins', headers=headers, json={'account': ACCOUNT})
    assert history.json()['rows'][0]['created_at'] == '2026-01-01T12:34:56Z'
    data.timeline.assert_called_once_with(UUID(ACCOUNT), 1)

    token = client.cookies.get(admin.COOKIE)
    assert client.delete('/admin/session', headers=headers).status_code == 204
    client.cookies.set(admin.COOKIE, token)
    assert client.post('/admin/data', headers=headers, json={}).status_code == 401


def test_admin_sessions_expire(dashboard, monkeypatch):
    client, data = dashboard
    headers = {'Origin': ORIGIN}
    monkeypatch.setattr(admin, 'monotonic', lambda: 10)
    assert client.post('/admin/session', headers=headers, json={'password': PASSWORD}).status_code == 204
    monkeypatch.setattr(admin, 'monotonic', lambda: 10 + admin.SESSION_SECONDS)
    assert client.post('/admin/data', headers=headers, json={}).status_code == 401
    data.overview.assert_not_called()


def test_admin_limits_password_guesses(dashboard, monkeypatch):
    client, _ = dashboard
    verify = Mock(return_value=False)
    monkeypatch.setattr(admin, 'password_matches', verify)
    for _ in range(10):
        assert client.post('/admin/session', headers={'Origin': ORIGIN}, json={'password': PASSWORD}).status_code == 401
    response = client.post('/admin/session', headers={'Origin': ORIGIN}, json={'password': PASSWORD})
    assert response.status_code == 429 and 'retry-after' in response.headers
    assert verify.call_count == 10


def test_dedicated_database_role_and_verified_tls_required():
    with pytest.raises(ValueError):
        DashboardData('postgresql://postgres@example.org/postgres?sslmode=verify-full')
    with pytest.raises(ValueError):
        DashboardData('postgresql://claimmesh_dashboard@example.org/postgres?sslmode=require')
    DashboardData('postgresql://claimmesh_dashboard.example@example.org/postgres?sslmode=verify-full')


def test_usage_is_recorded_without_posts_and_links(monkeypatch, tmp_path):
    from app import main

    monkeypatch.setattr(main, 'load_dotenv', lambda _: None)
    monkeypatch.setenv('CHROMA_PATH', str(tmp_path))
    monkeypatch.delenv('CLAIMMESH_SUPABASE_URL', raising=False)
    monkeypatch.delenv('CLAIMMESH_SUPABASE_PUBLISHABLE_KEY', raising=False)
    monkeypatch.setattr(main.BetaAccess, 'consume', lambda _self, _header: ACCOUNT)
    data = Mock(spec=DashboardData)
    monkeypatch.setattr(main, 'configure_admin', lambda *_: data)
    pipeline = Mock()
    pipeline.stream.side_effect = lambda *_args, **_kwargs: (state for state in [{'final_output': []}])
    with TestClient(main.create_app(lambda: pipeline)) as client:
        assert client.post('/api/check', json={'source': 'twitter', 'text': 'Private example content.'}).status_code == 200
        response = client.post('/beta/check', json={
            'source': 'linkedin', 'text': 'Synthetic browser post.', 'url': 'https://www.linkedin.com/posts/test',
        })
        assert response.json() == {'claims': []}
    data.record_check.assert_has_calls([
        call(None, 'web', 'paste', 'completed'), call(ACCOUNT, 'extension', 'linkedin', 'completed'),
    ], any_order=True)
    assert data.record_check.call_count == 2
