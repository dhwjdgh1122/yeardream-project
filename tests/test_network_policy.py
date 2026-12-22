import socket
from types import SimpleNamespace

import httpx
import pytest

from backend.app import browser, crawler, network_policy
from backend.app.limits import Deadline
from backend.app.network_policy import UnsafeDestination, normalize_http_url, validate_public_url


@pytest.mark.parametrize('url', [
    'file:///etc/passwd', 'ftp://example.com/file', 'https://user:secret@example.com',
    'https://example.com\\@localhost', 'https://example.com\n/private',
    'https://[fe80::1%25eth0]/', 'https://example.com:0/', 'https://example.com:99999/',
    'https://%31%32%37.0.0.1/',
])
def test_invalid_url_never_reaches_dns(monkeypatch, url):
    monkeypatch.setattr(network_policy, '_resolve_addresses',
                        lambda *args: pytest.fail('Invalid URLs must fail before DNS'))
    with pytest.raises(UnsafeDestination):
        validate_public_url(url)


@pytest.mark.parametrize('host', [
    'localhost', 'api.localhost', 'printer.local', '127.0.0.1', '0.0.0.0',
    '10.2.3.4', '172.16.0.1', '192.168.1.1', '169.254.169.254', '100.64.0.1',
    '192.0.2.1', '198.18.0.1', '224.0.0.1', '255.255.255.255', '[::1]',
    '[::]', '[fc00::1]', '[fe80::1]', '[fec0::1]', '[ff02::1]', '[2001:db8::1]',
    '[::ffff:127.0.0.1]', '[64:ff9b::7f00:1]', '[2002:7f00:1::]',
])
def test_non_public_literal_or_local_name_is_blocked_without_dns(monkeypatch, host):
    monkeypatch.setattr(network_policy, '_resolve_addresses',
                        lambda *args: pytest.fail('Local addresses must fail without DNS'))
    with pytest.raises(UnsafeDestination):
        validate_public_url(f'https://{host}/')


@pytest.mark.parametrize('answers', [[], ['127.0.0.1'], ['8.8.8.8', '10.0.0.1'],
                                     ['2606:4700:4700::1111', '::1']])
def test_dns_must_resolve_exclusively_to_public_addresses(monkeypatch, answers):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: answers)
    with pytest.raises(UnsafeDestination):
        validate_public_url('https://public-looking.example/')


def test_dns_failure_is_closed(monkeypatch):
    def fail(*args):
        raise socket.gaierror('synthetic DNS failure')
    monkeypatch.setattr(network_policy, '_resolve_addresses', fail)
    with pytest.raises(UnsafeDestination, match='DNS'):
        validate_public_url('https://public-looking.example/')


@pytest.mark.parametrize('host', ['2130706433', '0177.0.0.1', '0x7f000001'])
def test_alternate_numeric_hosts_use_actual_resolver_result(monkeypatch, host):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: ['127.0.0.1'])
    with pytest.raises(UnsafeDestination):
        validate_public_url(f'http://{host}/')


def test_public_url_is_normalized_and_dns_is_checked_on_every_call(monkeypatch):
    calls = []
    def resolve(host, port):
        calls.append((host, port))
        return ['8.8.8.8', '2606:4700:4700::1111']
    monkeypatch.setattr(network_policy, '_resolve_addresses', resolve)
    assert validate_public_url('EXAMPLE.COM./page#section') == 'https://example.com/page'
    assert validate_public_url('https://example.com/page') == 'https://example.com/page'
    assert calls == [('example.com', 443), ('example.com', 443)]
    assert normalize_http_url('https://예시.한국/') == 'https://xn--vv4b11d.xn--3e0b707e/'


def mock_http(monkeypatch, handler):
    client_class = httpx.Client
    def client(**kwargs):
        assert kwargs['follow_redirects'] is False
        assert kwargs['trust_env'] is False
        return client_class(transport=httpx.MockTransport(handler), **kwargs)
    monkeypatch.setattr(crawler.httpx, 'Client', client)


@pytest.mark.parametrize('target', [
    'http://127.0.0.1/admin', 'http://169.254.169.254/metadata',
    'file:///private', 'https://user:password@example.com/',
])
def test_redirect_is_checked_before_next_http_request(monkeypatch, target):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: ['8.8.8.8'])
    requested = []
    def respond(request):
        requested.append(str(request.url))
        return httpx.Response(302, headers={'location': target})
    mock_http(monkeypatch, respond)
    with pytest.raises(UnsafeDestination):
        crawler.fetch_html('https://example.com/start')
    assert requested == ['https://example.com/start']


def test_public_redirect_chain_checks_each_hop_and_preserves_final_url(monkeypatch):
    resolved = []
    monkeypatch.setattr(network_policy, '_resolve_addresses',
                        lambda host, port: resolved.append(host) or ['8.8.8.8'])
    responses = {
        '/start': httpx.Response(301, headers={'location': '/middle'}),
        '/middle': httpx.Response(307, headers={'location': '/final'}),
        '/final': httpx.Response(200, text='<p>Final</p>', headers={'content-type': 'text/html'}),
    }
    mock_http(monkeypatch, lambda request: responses[request.url.path])
    html, url = crawler.fetch_html('https://example.com/start')
    assert html == '<p>Final</p>' and url == 'https://example.com/final'
    assert resolved == ['example.com'] * 3


def test_same_host_dns_change_is_rechecked_after_redirect(monkeypatch):
    answers = iter([['8.8.8.8'], ['127.0.0.1']])
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: next(answers))
    requested = []
    def respond(request):
        requested.append(request.url.path)
        return httpx.Response(302, headers={'location': '/next'})
    mock_http(monkeypatch, respond)
    with pytest.raises(UnsafeDestination):
        crawler.fetch_html('https://example.com/start')
    assert requested == ['/start']


def test_redirect_loop_has_a_bounded_request_count(monkeypatch):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: ['8.8.8.8'])
    requested = []
    def respond(request):
        requested.append(request.url.path)
        return httpx.Response(302, headers={'location': '/loop'})
    mock_http(monkeypatch, respond)
    with pytest.raises(ValueError, match='Too many redirects'):
        crawler.fetch_html('https://example.com/loop')
    assert len(requested) == crawler.MAX_REDIRECTS + 1


class FakeRoute:
    def __init__(self, url, resource='document', method='GET', status=200, headers=None):
        self.request = SimpleNamespace(url=url, resource_type=resource, method=method)
        self.status = status
        self.headers = headers or {}
        self.fetched = self.fulfilled = self.disposed = self.aborted = False

    def fetch(self, **kwargs):
        assert kwargs['max_redirects'] == 0
        assert kwargs['timeout'] > 0
        self.fetched = True
        return self

    def fulfill(self, response):
        assert response is self
        self.fulfilled = True

    def dispose(self):
        self.disposed = True

    def abort(self, **kwargs):
        self.aborted = True


@pytest.mark.parametrize('resource', ['document', 'script', 'stylesheet', 'xhr', 'fetch', 'image'])
def test_browser_private_requests_are_blocked_before_fetch(resource):
    renderer = browser.BrowserRenderer(Deadline.after(30))
    route = FakeRoute('http://127.0.0.1/internal', resource=resource)
    renderer._route_request(route)
    assert route.aborted and not route.fetched and not route.fulfilled
    assert renderer.network_warnings


def test_browser_public_request_is_fulfilled_and_response_disposed(monkeypatch):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: ['8.8.8.8'])
    route = FakeRoute('https://example.com/script.js', resource='script')
    renderer = browser.BrowserRenderer(Deadline.after(30))
    renderer._route_request(route)
    assert route.fetched and route.fulfilled and route.disposed and not route.aborted


def test_browser_redirect_cannot_bypass_request_interception(monkeypatch):
    monkeypatch.setattr(network_policy, '_resolve_addresses', lambda *args: ['8.8.8.8'])
    route = FakeRoute('https://example.com/', status=302,
                      headers={'location': 'http://127.0.0.1/private'})
    renderer = browser.BrowserRenderer(Deadline.after(30))
    renderer._route_request(route)
    assert route.fetched and route.aborted and route.disposed and not route.fulfilled
    assert '리다이렉트' in renderer.network_warnings[0]


def test_browser_write_request_is_not_sent():
    route = FakeRoute('https://example.com/update', method='POST')
    renderer = browser.BrowserRenderer(Deadline.after(30))
    renderer._route_request(route)
    assert route.aborted and not route.fetched


def test_browser_starting_private_url_is_rejected_before_navigation():
    renderer = browser.BrowserRenderer(Deadline.after(30))
    renderer.page = SimpleNamespace(goto=lambda *a, **kw: pytest.fail('Do not navigate'))
    with pytest.raises(UnsafeDestination):
        renderer.fetch('http://127.0.0.1/')


def test_browser_websocket_is_closed_without_connecting():
    closed = []
    renderer = browser.BrowserRenderer(Deadline.after(30))
    renderer._block_websocket(SimpleNamespace(close=lambda: closed.append(True)))
    assert closed == [True]
