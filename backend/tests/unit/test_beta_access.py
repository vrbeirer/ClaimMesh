from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import beta_access
from app.beta_access import BetaAccess


AUTH_ORIGIN = 'https://claimmesh-auth.example'
PUBLIC_KEY = 'sb_publishable_test'
FIRST = 'Bearer first.account.token'
SECOND = 'Bearer second.account.token'


@pytest.fixture(autouse=True)
def mock_accounts(monkeypatch):
    users = {
        FIRST: dict(id='00000000-0000-0000-0000-000000000001', email='first@example.com', email_confirmed_at='verified'),
        SECOND: dict(id='00000000-0000-0000-0000-000000000002', email='second@example.com', email_confirmed_at='verified'),
    }

    def response(url, *, headers, timeout, allow_redirects):
        assert url == f'{AUTH_ORIGIN}/auth/v1/user'
        assert headers['apikey'] == PUBLIC_KEY
        assert timeout == 5 and not allow_redirects
        user = users.get(headers['Authorization'])
        return Mock(status_code=200 if user else 401, json=Mock(return_value=user))

    monkeypatch.setattr(beta_access.requests, 'get', response)
    return users


def test_account_quota_is_independent_and_survives_restart(tmp_path, monkeypatch):
    database = tmp_path / 'beta.sqlite3'
    monkeypatch.setattr(beta_access, 'time', lambda: 3610)
    access = BetaAccess(database, AUTH_ORIGIN, PUBLIC_KEY, 2)
    access.initialize()

    for credential in (None, 'Bearer invalid.account.token'):
        with pytest.raises(HTTPException) as error:
            access.consume(credential)
        assert error.value.status_code == 401

    access.consume(FIRST)
    access.consume(FIRST)
    restarted = BetaAccess(database, AUTH_ORIGIN, PUBLIC_KEY, 2)
    restarted.initialize()
    with pytest.raises(HTTPException) as error:
        restarted.consume(FIRST)
    assert error.value.status_code == 429
    assert error.value.headers == {'Retry-After': '3590'}
    restarted.consume(SECOND)

    monkeypatch.setattr(beta_access, 'time', lambda: 7200)
    restarted.consume(FIRST)


def test_concurrent_checks_share_one_account_quota(tmp_path):
    access = BetaAccess(tmp_path / 'beta.sqlite3', AUTH_ORIGIN, PUBLIC_KEY, 3)
    access.initialize()

    def submit(_):
        try:
            access.consume(FIRST)
        except HTTPException as error:
            return error.status_code
        return 200

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(submit, range(6)))
    assert statuses.count(200) == 3
    assert statuses.count(429) == 3


def test_beta_rejects_disposable_and_unverified_accounts(tmp_path, mock_accounts):
    access = BetaAccess(tmp_path / 'beta.sqlite3', AUTH_ORIGIN, PUBLIC_KEY, 3)
    access.initialize()
    mock_accounts[FIRST]['email_confirmed_at'] = None
    with pytest.raises(HTTPException, match='Verify your email') as unverified:
        access.consume(FIRST)
    assert unverified.value.status_code == 403

    mock_accounts[FIRST].update(email='test@subdomain.MAILINATOR.COM', email_confirmed_at='verified')
    with pytest.raises(HTTPException, match='permanent email') as disposable:
        access.consume(FIRST)
    assert disposable.value.status_code == 403


def test_beta_route_returns_verdict_only_with_verified_account_and_quota(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setenv('CLAIMMESH_SUPABASE_URL', AUTH_ORIGIN)
    monkeypatch.setenv('CLAIMMESH_SUPABASE_PUBLISHABLE_KEY', PUBLIC_KEY)
    monkeypatch.delenv('CLAIMMESH_BETA_CHECKS_PER_HOUR', raising=False)
    monkeypatch.setattr(main, 'load_dotenv', lambda path: None)
    monkeypatch.setattr(beta_access, 'time', lambda: 3610)
    monkeypatch.setenv('CHROMA_PATH', str(tmp_path))
    pipeline = Mock()
    pipeline.stream.return_value = (state for state in [{'final_output': []}])
    payload = {'text': 'A synthetic test post.', 'source': 'linkedin'}

    with TestClient(main.create_app(lambda: pipeline)) as client:
        assert client.post('/beta/email-eligibility', json={'email': 'test@mailinator.com'}).status_code == 403
        assert client.post('/beta/email-eligibility', json={'email': 'test@example.com'}).status_code == 204
        assert client.post('/beta/check', json=payload).status_code == 401
        pipeline.stream.assert_not_called()
        headers = {'Authorization': FIRST}
        for _ in range(3):
            response = client.post('/beta/check', json=payload, headers=headers)
            assert response.status_code == 200
            assert response.json() == {'claims': []}
        limited = client.post('/beta/check', json=payload, headers=headers)
        assert limited.status_code == 429
        assert 1 <= int(limited.headers['Retry-After']) <= 3600
    pipeline.stream.assert_called_once()


def test_check_results_use_only_the_verified_server_account(tmp_path, monkeypatch, mock_accounts):
    from app import main

    monkeypatch.setenv('CLAIMMESH_SUPABASE_URL', AUTH_ORIGIN)
    monkeypatch.setenv('CLAIMMESH_SUPABASE_PUBLISHABLE_KEY', PUBLIC_KEY)
    monkeypatch.setenv('CHROMA_PATH', str(tmp_path))
    pipeline = Mock()

    def states(initial, *, stream_mode):
        claim = {'claim': initial.get('account', 'public'), 'verdict': 'unverified',
                 'confidence': 0, 'sources': [], 'retries_used': 0}
        yield {'final_output': [claim]}

    pipeline.stream.side_effect = states
    payload = {'text': 'Shared synthetic submission.', 'source': 'linkedin'}
    with TestClient(main.create_app(lambda: pipeline)) as client:
        first = client.post('/beta/check', json=payload, headers={'Authorization': FIRST})
        spoofed = client.post('/beta/check', json={**payload, 'account': mock_accounts[FIRST]['id']},
                              headers={'Authorization': SECOND})
        second = client.post('/beta/check', json=payload, headers={'Authorization': SECOND})
        public = client.post('/check', json=payload)
        assert spoofed.status_code == 422
        assert first.json()['claims'][0]['claim'] == mock_accounts[FIRST]['id']
        assert second.json()['claims'][0]['claim'] == mock_accounts[SECOND]['id']
        assert public.json()['claims'][0]['claim'] == 'public'
    assert pipeline.stream.call_count == 3
