"""Public HTTP(S) destinations only; this is not an operating-system egress firewall.

Resolve every destination immediately before requesting it and reject the whole
answer if any address is non-public. The HTTP/browser libraries resolve again
when connecting, so DNS rebinding still requires an external egress boundary.
"""

import ipaddress
import socket
from urllib.parse import urldefrag, urlsplit, urlunsplit


class UnsafeDestination(ValueError):
    """A destination cannot be used by this public-site collection tool."""


def normalize_http_url(raw_url: str) -> str:
    """Normalize input without DNS or network access; validate URL structure."""
    value = raw_url.strip()
    if not value:
        raise UnsafeDestination('URL is empty')
    if any(ord(char) <= 32 or ord(char) == 127 for char in value) or '\\' in value:
        raise UnsafeDestination('URL cannot contain whitespace, control characters or backslashes')
    if '://' not in value:
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
            raise UnsafeDestination('URL must use HTTP or HTTPS and include a host')
        if parsed.username is not None or parsed.password is not None:
            raise UnsafeDestination('URL credentials are not allowed')
        host = parsed.hostname.rstrip('.').encode('idna').decode('ascii').lower()
        if not host or '%' in host:
            raise UnsafeDestination('URL host is invalid or contains an IPv6 zone identifier')
        port = parsed.port
        if port == 0:
            raise UnsafeDestination('URL port must be between 1 and 65535')
    except (UnicodeError, ValueError) as exc:
        if isinstance(exc, UnsafeDestination):
            raise
        raise UnsafeDestination('URL host or port is invalid') from exc
    # Use the same canonical host for validation and for the HTTP library.
    authority = f'[{host}]' if ':' in host else host
    if port is not None:
        authority += f':{port}'
    return urldefrag(urlunsplit((parsed.scheme, authority, parsed.path, parsed.query, '')))[0]


def _is_public_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if (not address.is_global or address.is_multicast or address.is_reserved
            or address.is_unspecified or address.is_loopback or address.is_link_local):
        return False
    if isinstance(address, ipaddress.IPv6Address):
        if address.is_site_local:
            return False
        # Transition/translated addresses can conceal an IPv4 destination.
        if address.ipv4_mapped is not None or address.sixtofour is not None or address.teredo is not None:
            return False
        if address in ipaddress.ip_network('64:ff9b::/96'):
            return False
    return True


def _resolve_addresses(host: str, port: int) -> list[str]:
    return [result[4][0] for result in socket.getaddrinfo(
        host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)]


def validate_public_url(raw_url: str) -> str:
    """Reject local/private/ambiguous destinations before an outbound request."""
    url = normalize_http_url(raw_url)
    parsed = urlsplit(url)
    host = parsed.hostname
    if host == 'localhost' or host.endswith(('.localhost', '.local', '.localdomain')):
        raise UnsafeDestination('Only public Internet destinations are allowed')
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [str(literal)]
    else:
        try:
            addresses = _resolve_addresses(host, parsed.port or (443 if parsed.scheme == 'https' else 80))
        except OSError as exc:
            raise UnsafeDestination('Destination DNS resolution failed') from exc
    if not addresses or not all(_is_public_address(address) for address in addresses):
        raise UnsafeDestination('Destination must resolve exclusively to public Internet addresses')
    return url
