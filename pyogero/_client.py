"""Shared client orchestration for sync and async Ogero transports."""

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from ._http import check_response_auth_failure
from .const import HTTP_STATUS_BAD_REQUEST
from .exceptions import (
    OgeroCommunicationError,
    OgeroParseError,
    ReauthenticationFailedError,
)
from .types import (
    Account,
    BillInfo,
    ConsumptionInfo,
    Content,
    ErrorResponse,
    LoginResponse,
)
from .utils import parse_accounts, parse_bills, parse_consumption_info

REAUTH_FAILED_MSG = "Re-authentication failed"


def ensure_reauth_retries(max_retries: int) -> None:
    """Raise when the re-login retry budget is exhausted."""
    if max_retries < 0:
        raise ReauthenticationFailedError(REAUTH_FAILED_MSG)


@contextmanager
def _parse_errors(what: str) -> Iterator[None]:
    """Turn unexpected markup or payloads into ``OgeroParseError``.

    The portal is scraped, so a maintenance page or a changed layout shows up as
    ``ValueError``/``KeyError``/``IndexError`` deep inside a parser. Callers only
    need to handle the library's own exceptions.
    """
    try:
        yield
    except (ValueError, KeyError, IndexError, AttributeError) as ex:
        msg = f"Could not parse {what}: {ex!r}"
        raise OgeroParseError(msg) from ex


def validate_response_body(
    status: int,
    content_type: str | None,
    body: bytes,
) -> bytes:
    """Validate auth/HTTP status and return the response body for parsing."""
    json_body: ErrorResponse | None = None
    if (
        status == HTTP_STATUS_BAD_REQUEST
        and content_type is not None
        and "application/json" in content_type
    ):
        with _parse_errors("error response"):
            json_body = json.loads(body.decode())

    check_response_auth_failure(
        status,
        content_type,
        json_body=json_body,
        html_content=body,
    )

    if status >= HTTP_STATUS_BAD_REQUEST:
        msg = f"HTTP {status}"
        if json_body is not None:
            with _parse_errors("error response"):
                msg = json_body["error"]["message"]
        raise OgeroCommunicationError(msg)

    return body


def parse_login_response(body: bytes) -> LoginResponse:
    """Parse a successful login JSON body."""
    with _parse_errors("login response"):
        data = json.loads(body.decode())
        if not isinstance(data, dict) or not isinstance(data["SessionID"], str):
            msg = "SessionID missing"
            raise ValueError(msg)
        return data  # type: ignore[return-value]


def _parsed[T](what: str, parser: Callable[[Content], T], body: Content) -> T:
    with _parse_errors(what):
        return parser(body)


def fetch_accounts(body: bytes) -> list[Account]:
    """Parse dashboard HTML into accounts."""
    return _parsed("dashboard", parse_accounts, body)


def fetch_bill_info(body: bytes) -> BillInfo:
    """Parse bill HTML into bill info."""
    return _parsed("bills", parse_bills, body)


def fetch_consumption_info(body: bytes) -> ConsumptionInfo:
    """Parse consumption HTML."""
    return _parsed("consumption", parse_consumption_info, body)
