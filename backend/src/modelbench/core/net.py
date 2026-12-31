"""Outbound endpoint validation to prevent SSRF and credential leakage."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterable
from urllib.parse import urlsplit

DEFAULT_SCHEMES = ("http", "https")


class EndpointValidationError(ValueError):
    """Raised when an outbound endpoint URL is unsafe or malformed."""

    def __init__(self, message: str, *, code: str = "invalid_endpoint") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _is_disallowed_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return not ip.is_global


def _resolve_host(hostname: str, port: int) -> set[str]:
    try:
        records = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise EndpointValidationError(
            f"Endpoint host {hostname!r} could not be resolved.",
            code="unresolvable_endpoint",
        ) from exc
    return {str(record[4][0]) for record in records}


def validate_endpoint_url(
    value: str,
    *,
    allowed_hosts: Iterable[str] = (),
    allow_private: bool = False,
    allowed_schemes: tuple[str, ...] = DEFAULT_SCHEMES,
    resolve_dns: bool = True,
) -> str:
    """Validate an outbound HTTP(S)-style endpoint URL.

    Credentials in the URL, unexpected schemes, private network addresses and
    cloud metadata endpoints are rejected unless the host is explicitly
    allowlisted or private endpoints are enabled for the deployment.
    """

    raw = value.strip()
    if not raw:
        raise EndpointValidationError("Endpoint URL is required.")
    parsed = urlsplit(raw)
    scheme = parsed.scheme.lower()
    if scheme not in allowed_schemes:
        allowed = ", ".join(allowed_schemes)
        raise EndpointValidationError(
            f"Endpoint URL scheme must be one of: {allowed}.",
            code="unsupported_endpoint_scheme",
        )
    if parsed.username is not None or parsed.password is not None:
        raise EndpointValidationError(
            "Endpoint URL must not contain embedded credentials.",
            code="credentials_in_endpoint",
        )
    if parsed.fragment:
        raise EndpointValidationError(
            "Endpoint URL must not contain a fragment.",
            code="invalid_endpoint",
        )
    hostname = parsed.hostname
    if not hostname:
        raise EndpointValidationError("Endpoint URL must include a hostname.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise EndpointValidationError("Endpoint URL contains an invalid port.") from exc
    effective_port = port or (443 if scheme == "https" else 80)
    normalised_host = hostname.lower().rstrip(".")
    allowlist = {host.strip().lower().rstrip(".") for host in allowed_hosts if host.strip()}
    if normalised_host in allowlist or allow_private:
        return raw
    if normalised_host in {"localhost", "0.0.0.0", "::1"} or normalised_host.endswith(  # noqa: S104
        (".localhost", ".local", ".internal")
    ):
        raise EndpointValidationError(
            "Private and local network endpoints are not allowed.",
            code="blocked_endpoint",
        )
    addresses: set[str]
    try:
        ipaddress.ip_address(normalised_host)
    except ValueError:
        if not resolve_dns:
            return raw
        addresses = _resolve_host(normalised_host, effective_port)
    else:
        addresses = {normalised_host}
    if any(_is_disallowed_ip(address) for address in addresses):
        raise EndpointValidationError(
            "Private, loopback, link-local and reserved addresses are not allowed.",
            code="blocked_endpoint",
        )
    return raw
