"""Shared HTTP helpers for sync and async Ogero clients."""

from .const import HTTP_STATUS_BAD_REQUEST, HTTP_STATUS_OK, INVALID_CREDENTIALS_CODE
from .exceptions import (
    AuthenticationException,
    InvalidCredentialsError,
    SessionExpiredError,
)
from .types import Account, ErrorResponse
from .utils import parse_error_message

LOGIN_REQUIRED_PREFIX = "You are required to login"


def validate_credentials(username: str, password: str) -> None:
    """Raise if username or password is missing."""
    if not (username and password):
        msg = "You need to supply both username and password"
        raise AuthenticationException(msg)


def build_request_params(
    session_id: str,
    username: str,
    account: Account | None = None,
) -> dict[str, str]:
    """Build URL format_map params for authenticated requests."""
    if not session_id:
        msg = "Login first"
        raise AuthenticationException(msg)

    return {
        "session_id": session_id,
        "username": username,
        "phone_account": account.phone if account else "",
        "internet_account": account.internet if account else "",
    }


def check_response_auth_failure(
    status: int,
    content_type: str | None,
    *,
    json_body: ErrorResponse | None = None,
    html_content: str | bytes | None = None,
) -> None:
    """Raise AuthenticationException when the response indicates auth failure."""
    if (
        status == HTTP_STATUS_BAD_REQUEST
        and content_type is not None
        and "application/json" in content_type
        and json_body is not None
    ):
        error = json_body["error"]
        msg = error["message"]
        code = error.get("code")
        if code is not None and str(code) == INVALID_CREDENTIALS_CODE:
            raise InvalidCredentialsError(msg, code=code)
        raise AuthenticationException(msg, code=code)

    if (
        status == HTTP_STATUS_OK
        and content_type is not None
        and "text/html" in content_type
        and html_content is not None
    ):
        msg = parse_error_message(html_content)
        if msg is not None and msg.startswith(LOGIN_REQUIRED_PREFIX):
            raise SessionExpiredError(msg)
