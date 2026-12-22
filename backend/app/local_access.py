"""Request boundary for the bundled, single-user loopback application.

Browser requests must come from this exact origin, including the port. Host
validation also rejects a public hostname that resolves to the loopback socket.
Headerless command-line clients remain supported; this is not authentication
against other processes or users on the same computer.
"""

from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


LOCAL_HOSTS = frozenset({'127.0.0.1', 'localhost', '::1'})


def origin_tuple(value: str, *, referer: bool = False):
    """Parse an HTTP origin without accepting credentials or ambiguous URLs."""
    if not value or any(character.isspace() or ord(character) < 32 for character in value):
        return None
    if '\\' in value or (not referer and any(character in value for character in '?#')):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
            return None
        if parsed.username is not None or parsed.password is not None:
            return None
        if not referer and (parsed.path or parsed.query or parsed.fragment):
            return None
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        if parsed.port == 0 or not 1 <= port <= 65535:
            return None
        # urllib accepts an empty port (host:); browsers do not serialize it.
        if parsed.netloc.endswith(':'):
            return None
        return parsed.scheme, parsed.hostname, port
    except ValueError:
        return None


class LocalAccessMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        hosts = headers.getlist('host')
        request_origin = None
        if len(hosts) == 1:
            request_origin = origin_tuple(f"{scope['scheme']}://{hosts[0]}")
        if request_origin is None or request_origin[1] not in LOCAL_HOSTS:
            await JSONResponse({'detail': 'A loopback Host header is required.'}, status_code=400)(
                scope, receive, send)
            return

        origins = headers.getlist('origin')
        is_api = scope.get('path', '').startswith('/api/')
        forbidden = len(origins) > 1 or (bool(origins) and origin_tuple(origins[0]) != request_origin)
        if is_api:
            # Same-site includes other ports: only same-origin is trusted.
            fetch_sites = headers.getlist('sec-fetch-site')
            forbidden |= len(fetch_sites) > 1 or (bool(fetch_sites) and fetch_sites[0] not in {'same-origin', 'none'})
            # A fallback for browsers that omit Origin on GET or older clients.
            referers = headers.getlist('referer')
            if not origins and referers:
                forbidden |= len(referers) != 1 or origin_tuple(referers[0], referer=True) != request_origin
        if forbidden:
            await JSONResponse({'detail': 'Cross-origin requests are not allowed.'}, status_code=403)(
                scope, receive, send)
            return

        async def send_protected(message):
            if message['type'] == 'http.response.start':
                response_headers = list(message.get('headers', []))
                response_headers.extend([
                    (b'x-content-type-options', b'nosniff'),
                    (b'x-frame-options', b'DENY'),
                    (b'content-security-policy', b"frame-ancestors 'none'"),
                    (b'referrer-policy', b'no-referrer'),
                ])
                if is_api:
                    response_headers.append((b'cache-control', b'no-store'))
                message = {**message, 'headers': response_headers}
            await send(message)

        await self.app(scope, receive, send_protected)
