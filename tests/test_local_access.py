"""Local-only request policy; all requests use the in-process ASGI test client."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.local_access import LocalAccessMiddleware


@pytest.mark.parametrize('authority', ['127.0.0.1:8000', 'localhost:9000', '[::1]:8000'])
def test_loopback_hosts_and_exact_browser_origins_are_allowed(authority, monkeypatch):
    origin = f'http://{authority}'
    monkeypatch.setattr(main.jobs, 'cancel', lambda job_id: {'id': job_id, 'status': 'cancelled'})
    with TestClient(main.app, base_url=origin) as client:
        assert client.get('/api/health').status_code == 200
        response = client.post('/api/jobs/fixture/cancel', headers={
            'Origin': origin, 'Sec-Fetch-Site': 'same-origin',
        })
        assert response.status_code == 200
        assert response.json()['status'] == 'cancelled'


@pytest.mark.parametrize('host', [
    'example.com', 'testserver', '127.0.0.1.example.com', '192.168.1.2',
    '0.0.0.0', '127.0.0.2', 'localhost.', 'localhost:bad', 'localhost:',
    'localhost:0', 'localhost:65536', 'user@localhost', 'localhost/path',
    'localhost?', 'localhost#', 'localhost:8000,localhost:8000', '[::1',
])
def test_foreign_or_malformed_host_is_rejected(host):
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        response = client.get('/api/health', headers={'Host': host})
    assert response.status_code == 400


def test_duplicate_host_is_rejected():
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        response = client.get('/api/health', headers=[
            ('Host', '127.0.0.1:8000'), ('Host', 'localhost:8000'),
        ])
        assert response.status_code == 400


def test_missing_host_is_rejected_before_dispatch():
    # TestClient automatically supplies Host, so exercise this ASGI case directly.
    messages = []

    async def unexpected(*args):
        pytest.fail('Missing Host reached an API handler')

    async def receive():
        return {'type': 'http.request', 'body': b''}

    async def send(message):
        messages.append(message)

    asyncio.run(LocalAccessMiddleware(unexpected)(
        {'type': 'http', 'scheme': 'http', 'headers': []}, receive, send))
    assert messages[0]['status'] == 400


@pytest.mark.parametrize('origin', [
    'https://example.com', 'null', 'http://127.0.0.1:9000',
    'https://127.0.0.1:8000', 'http://localhost:8000',
    'http://user@127.0.0.1:8000', 'http://127.0.0.1:8000/path',
    'http://127.0.0.1:8000?', 'http://127.0.0.1:8000#',
    'http://127.0.0.1:8000 http://example.com',
])
def test_cross_origin_reads_and_writes_are_rejected_before_handlers(origin, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('Rejected request reached an API handler')

    monkeypatch.setattr(main, 'history_call', unexpected)
    monkeypatch.setattr(main.jobs, 'cancel', unexpected)
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        assert client.get('/api/history', headers={'Origin': origin}).status_code == 403
        assert client.post('/api/jobs/fixture/cancel', headers={'Origin': origin}).status_code == 403


def test_duplicate_origin_and_fetch_metadata_are_rejected():
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        response = client.get('/api/history', headers=[
            ('Origin', 'http://127.0.0.1:8000'), ('Origin', 'http://127.0.0.1:8000'),
        ])
        assert response.status_code == 403
        response = client.get('/api/history', headers=[
            ('Sec-Fetch-Site', 'same-origin'), ('Sec-Fetch-Site', 'cross-site'),
        ])
        assert response.status_code == 403


@pytest.mark.parametrize('site', ['cross-site', 'same-site', 'invalid'])
def test_fetch_metadata_blocks_requests_without_origin(site):
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        headers = {'Sec-Fetch-Site': site}
        assert client.get('/api/history', headers=headers).status_code == 403
        assert client.post('/api/jobs/fixture/cancel', headers=headers).status_code == 403


def test_referer_fallback_and_headerless_cli():
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        assert client.get('/api/history', headers={
            'Referer': 'http://127.0.0.1:8000/history?view=recent',
        }).status_code == 200
        assert client.get('/api/history', headers={
            'Referer': 'http://127.0.0.1:9000/history',
        }).status_code == 403
        assert client.get('/api/history', headers={
            'Referer': 'https://example.com/',
        }).status_code == 403
        response = client.get('/api/history')
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        assert response.headers['x-content-type-options'] == 'nosniff'


def test_external_navigation_to_ui_is_allowed_but_embedding_is_disabled():
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        response = client.get('/', headers={'Sec-Fetch-Site': 'cross-site'})
    assert response.status_code == 200
    assert response.headers['x-frame-options'] == 'DENY'
    assert response.headers['content-security-policy'] == "frame-ancestors 'none'"
    assert response.headers['referrer-policy'] == 'no-referrer'


def test_forwarded_headers_do_not_authorize_a_foreign_origin():
    with TestClient(main.app, base_url='http://127.0.0.1:8000') as client:
        response = client.get('/api/history', headers={
            'Origin': 'https://example.com',
            'Forwarded': 'host=example.com;proto=https',
            'X-Forwarded-Host': 'example.com', 'X-Forwarded-Proto': 'https',
        })
    assert response.status_code == 403
