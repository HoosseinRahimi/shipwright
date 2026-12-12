"""Thin App Store Connect client.

Deliberately thin: one ``request()`` method that maps HTTP status to the project's
error taxonomy, plus a token cache. Business logic lives in ``core.py`` so it can
be tested without HTTP at all.
"""

from __future__ import annotations

import json
import time

import httpx

from ..errors import AuthError, Conflict, NetworkError, NotFound, RateLimited, ValidationFailed
from .auth import Credentials
from .endpoints import BASE_URL


class AscClient:
    mode = "live"

    def __init__(
        self,
        credentials: Credentials,
        *,
        transport: httpx.BaseTransport | None = None,
        base_url: str = BASE_URL,
        timeout: float = 30.0,
    ) -> None:
        self._credentials = credentials
        self._base_url = base_url.rstrip("/")
        self._http = httpx.Client(transport=transport, timeout=timeout)
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    # -- auth ---------------------------------------------------------------
    def _authorization(self) -> str:
        now = time.time()
        if self._token is None or now >= self._token_expires_at - 60:
            self._token = self._credentials.token(ttl=600, now=now)
            self._token_expires_at = now + 600
        return f"Bearer {self._token}"

    # -- transport ----------------------------------------------------------
    def request(self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None) -> dict:
        url = path if path.startswith("http") else f"{self._base_url}{path}"
        try:
            response = self._http.request(
                method,
                url,
                params=params,
                content=json.dumps(json_body).encode("utf-8") if json_body is not None else None,
                headers={
                    "Authorization": self._authorization(),
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )
        except httpx.HTTPError as exc:  # DNS, TLS, connect timeout
            raise NetworkError(f"Could not reach App Store Connect: {type(exc).__name__}") from exc
        return self._handle(response)

    @staticmethod
    def _handle(response: httpx.Response) -> dict:
        status = response.status_code
        if status in (200, 201, 202):
            if not response.content:
                return {}
            try:
                return response.json()
            except ValueError as exc:
                raise NetworkError("App Store Connect returned a non-JSON body.") from exc
        detail = _error_detail(response)
        if status == 401:
            raise AuthError()
        if status == 403:
            raise AuthError("API key does not have permission for this resource.")
        if status == 404:
            raise NotFound(f"Resource not found: {detail}")
        if status == 409:
            raise Conflict(f"State conflict: {detail}")
        if status == 429:
            retry_after = response.headers.get("Retry-After")
            raise RateLimited("App Store Connect rate limit hit.", retry_after=float(retry_after) if retry_after else None)
        if status >= 500:
            raise NetworkError(f"App Store Connect returned {status}. Try again shortly.")
        raise ValidationFailed(f"Request rejected ({status}): {detail}")


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200] if response.text else "no detail"
    errors = body.get("errors") or []
    if not errors:
        return "no detail"
    first = errors[0]
    title = first.get("title", "")
    detail = first.get("detail", "")
    return f"{title}: {detail}".strip(": ").strip()