"""Trusted browser-proxy client IP resolution.

The Next.js server proxies browser requests to the API. Its direct peer address
is the proxy container/function, not the end user, so production deployments
configure a shared secret that lets only that proxy supply the original client
IP for rate limiting, login throttling, and session audit fields.
"""

from __future__ import annotations

import hmac
from ipaddress import ip_address

from starlette.datastructures import Headers

PROXY_TOKEN_HEADER = "x-modelbench-proxy-token"  # noqa: S105 - header name, not a secret
CLIENT_IP_HEADER = "x-modelbench-client-ip"


def resolve_client_ip(
    headers: Headers,
    peer_host: str | None,
    proxy_shared_secret: str | None,
) -> str | None:
    """Return the verified forwarded client IP, or the direct peer address."""

    if proxy_shared_secret:
        supplied_token = headers.get(PROXY_TOKEN_HEADER)
        if supplied_token is not None and hmac.compare_digest(
            supplied_token.encode("utf-8"),
            proxy_shared_secret.encode("utf-8"),
        ):
            forwarded = headers.get(CLIENT_IP_HEADER, "").strip()
            if forwarded:
                try:
                    return str(ip_address(forwarded))
                except ValueError:
                    pass
    return peer_host
