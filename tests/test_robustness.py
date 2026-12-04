"""Robustness and Python 3.14 behaviour of the clients and types."""

import annotationlib
import asyncio
import dataclasses
import re
from typing import TypeAliasType

import aiohttp
import pytest
import requests
import requests_mock
from aioresponses import aioresponses

import pyogero
import pyogero.asyncio
from pyogero import types, utils
from pyogero._client import REAUTH_FAILED_MSG
from pyogero.const import API_ENDPOINTS, DEFAULT_TIMEOUT
from pyogero.exceptions import (
    AuthenticationException,
    InvalidCredentialsError,
    OgeroCommunicationError,
    OgeroParseError,
    ReauthenticationFailedError,
    SessionExpiredError,
)

from .mock_data import (
    MOCK_SESSION_ID,
    failed_login_response,
    html_headers,
    json_headers,
    successful_login_response,
    unauthorized_response,
)

LOGIN_URL = API_ENDPOINTS["login"]
ANY_PAGE = re.compile(r"^https://ogero\.gov\.lb/myogero/.*")


@pytest.fixture
def aio_mock():
    """Mocked aiohttp requests."""
    with aioresponses() as mock:
        yield mock


def _login_ok(mock: aioresponses, *, repeat: bool = False) -> None:
    payload, status, headers = successful_login_response()
    mock.post(LOGIN_URL, status=status, payload=payload, headers=headers, repeat=repeat)


def _login_required(mock: aioresponses, *, repeat: bool = False) -> None:
    body, status, headers = unauthorized_response()
    mock.get(ANY_PAGE, status=status, body=body, headers=headers, repeat=repeat)


# -- exception hierarchy ------------------------------------------------------


def test_new_exceptions_are_authentication_exceptions() -> None:
    """Existing ``except AuthenticationException`` handlers keep working."""
    assert issubclass(SessionExpiredError, AuthenticationException)
    assert issubclass(ReauthenticationFailedError, AuthenticationException)


@pytest.mark.asyncio
async def test_login_rejection_is_a_plain_authentication_error(aio_mock) -> None:
    """Bad credentials are not reported as an expired session."""
    payload, status, headers = failed_login_response()
    aio_mock.post(LOGIN_URL, status=status, payload=payload, headers=headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "bad", session=session)
        with pytest.raises(AuthenticationException) as exc:
            await client.login()
    assert not isinstance(exc.value, SessionExpiredError | ReauthenticationFailedError)


@pytest.mark.asyncio
async def test_failed_relogin_raises_reauthentication_failed(aio_mock) -> None:
    """A login that works but whose session is refused again is distinguishable."""
    _login_ok(aio_mock, repeat=True)
    _login_required(aio_mock, repeat=True)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        client.session_id = MOCK_SESSION_ID
        with pytest.raises(ReauthenticationFailedError) as exc:
            await client.get_accounts()
    assert str(exc.value) == REAUTH_FAILED_MSG


def test_failed_relogin_raises_reauthentication_failed_sync() -> None:
    """Same for the requests based client."""
    login, status, headers = successful_login_response()
    body, page_status, page_headers = unauthorized_response()
    with requests_mock.Mocker() as mock:
        mock.post(LOGIN_URL, json=login, status_code=status, headers=headers)
        mock.get(ANY_PAGE, text=body, status_code=page_status, headers=page_headers)
        client = pyogero.Ogero("user", "pass")
        client.session_id = MOCK_SESSION_ID
        with pytest.raises(ReauthenticationFailedError):
            client.get_accounts()


# -- malformed payloads -------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "headers"),
    [
        ("<html>maintenance</html>", html_headers),
        ('{"NotSessionID": 1}', json_headers),
        ("[1, 2]", json_headers),
        ('{"SessionID": 5}', json_headers),
    ],
)
@pytest.mark.asyncio
async def test_malformed_login_is_a_parse_error(aio_mock, body, headers) -> None:
    """A maintenance page or odd JSON on login is not a KeyError/ValueError."""
    aio_mock.post(LOGIN_URL, status=200, body=body, headers=headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        with pytest.raises(OgeroParseError):
            await client.login()


def test_malformed_login_is_a_parse_error_sync() -> None:
    """Same for the requests based client."""
    with requests_mock.Mocker() as mock:
        mock.post(LOGIN_URL, text="<html>maintenance</html>", headers=html_headers)
        with pytest.raises(OgeroParseError):
            pyogero.Ogero("user", "pass").login()


@pytest.mark.asyncio
async def test_unparseable_error_response_is_a_parse_error(aio_mock) -> None:
    """A 400 that claims to be JSON but is not."""
    aio_mock.post(LOGIN_URL, status=400, body="oops", headers=json_headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        with pytest.raises(OgeroParseError):
            await client.login()


@pytest.mark.parametrize(
    ("method", "page"),
    [
        (
            "get_accounts",
            '<select id="changnumber"><option value="1">x</option></select>',
        ),
        (
            "get_bill_info",
            '<span class="BillOutstandingSection1"><span>not-a-number</span></span>'
            '<table class="BillTable"></table>',
        ),
        (
            "get_consumption_info",
            '<div class="MyConsumptionGrid"><span>Total Quota</span>'
            "<span>lots</span></div>",
        ),
    ],
)
@pytest.mark.asyncio
async def test_parser_failures_are_parse_errors(aio_mock, method, page) -> None:
    """Layout changes surface as OgeroParseError, not KeyError/ValueError."""
    _login_ok(aio_mock)
    aio_mock.get(ANY_PAGE, status=200, body=page, headers=html_headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        with pytest.raises(OgeroParseError):
            await getattr(client, method)()


# -- timeouts -----------------------------------------------------------------


@pytest.mark.parametrize("error", [TimeoutError(), aiohttp.ServerTimeoutError()])
@pytest.mark.asyncio
async def test_timeouts_are_communication_errors(aio_mock, error) -> None:
    """Timeouts are reported like any other communication problem."""
    aio_mock.post(LOGIN_URL, exception=error)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        with pytest.raises(OgeroCommunicationError):
            await client.login()


@pytest.mark.asyncio
async def test_request_timeout_is_applied(aio_mock) -> None:
    """Both requests carry a total timeout."""
    _login_ok(aio_mock)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session, timeout=7)
        await client.login()
    (call,) = next(iter(aio_mock.requests.values()))
    assert call.kwargs["timeout"].total == 7
    assert pyogero.asyncio.Ogero("u", "p", session=None).timeout == DEFAULT_TIMEOUT  # type: ignore[arg-type]


def test_sync_request_timeout_is_applied() -> None:
    """The requests based client never waits forever."""
    login, status, headers = successful_login_response()
    with requests_mock.Mocker() as mock:
        mock.post(LOGIN_URL, json=login, status_code=status, headers=headers)
        pyogero.Ogero("user", "pass", timeout=9).login()
        assert mock.last_request.timeout == 9
        assert pyogero.Ogero("u", "p").timeout == DEFAULT_TIMEOUT

        mock.post(LOGIN_URL, exc=requests.exceptions.ConnectTimeout)
        with pytest.raises(OgeroCommunicationError):
            pyogero.Ogero("user", "pass").login()


# -- concurrency --------------------------------------------------------------


@pytest.mark.asyncio
async def test_async_calls_are_serialized() -> None:
    """Ogero has one session per account: calls on a client never overlap."""
    client = pyogero.asyncio.Ogero("user", "pass", session=None)  # type: ignore[arg-type]
    in_flight = 0
    max_in_flight = 0

    async def fake_request(*_args: object) -> bytes:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0)
        in_flight -= 1
        return b""

    client._request_get = fake_request  # type: ignore[method-assign]
    await asyncio.gather(*(client.request_get("https://x/") for _ in range(5)))
    assert max_in_flight == 1


@pytest.mark.asyncio
async def test_relogin_does_not_deadlock_on_the_lock(aio_mock) -> None:
    """The internal retry re-enters login/request without taking the lock twice."""
    _login_ok(aio_mock, repeat=True)
    _login_required(aio_mock)  # first page request: session already invalid
    aio_mock.get(
        ANY_PAGE,
        status=200,
        body='<select id="changnumber"><option value="1" value2="2">x</option>'
        "</select>",
        headers=html_headers,
    )
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        client.session_id = "stale"
        async with asyncio.timeout(5):
            accounts = await client.get_accounts()
    assert [(a.phone, a.internet) for a in accounts] == [("1", "2")]


# -- Python 3.14 -------------------------------------------------------------


def test_annotations_resolve_without_future_import() -> None:
    """Deferred annotations (PEP 649) evaluate for every dataclass."""
    for obj in vars(types).values():
        if isinstance(obj, type) and dataclasses.is_dataclass(obj):
            annotationlib.get_annotations(obj, format=annotationlib.Format.VALUE)


def test_dataclasses_use_slots() -> None:
    """Result objects carry no per-instance dict."""
    for cls in (
        types.Account,
        types.BillAmount,
        types.Bill,
        types.BillInfo,
        types.ConsumptionInfo,
    ):
        assert "__slots__" in vars(cls), cls
    assert not hasattr(types.Account(), "__dict__")


def test_bill_amount_parse_returns_subclass_type() -> None:
    """``parse`` is a classmethod returning ``Self``."""

    class Sub(types.BillAmount):
        pass

    assert type(Sub.parse("1,234 L.L.")) is Sub
    assert types.BillAmount.parse("1,234 L.L.") == types.BillAmount(1234, "LBP")


def test_content_alias() -> None:
    """``Content`` is a PEP 695 type alias."""
    assert isinstance(types.Content, TypeAliasType)
    assert types.Content.__value__ == bytes | str


# -- error codes and credentials ----------------------------------------------


@pytest.mark.asyncio
async def test_wrong_credentials_raise_invalid_credentials_with_code(aio_mock) -> None:
    """Ogero's 'wrong username/password' (code 2002) has its own exception."""
    payload, status, headers = failed_login_response()
    aio_mock.post(LOGIN_URL, status=status, payload=payload, headers=headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "bad", session=session)
        with pytest.raises(InvalidCredentialsError) as exc:
            await client.login()
    assert exc.value.code == "2002"
    assert str(exc.value) == "Wrong username/password combination"


@pytest.mark.asyncio
async def test_other_rejections_keep_their_code_but_are_not_credentials(
    aio_mock,
) -> None:
    """Any other error code is a plain AuthenticationException carrying the code."""
    body = '{"error": {"code": 5000, "message": "Service unavailable"}}'
    aio_mock.post(LOGIN_URL, status=400, body=body, headers=json_headers)
    async with aiohttp.ClientSession() as session:
        client = pyogero.asyncio.Ogero("user", "pass", session=session)
        with pytest.raises(AuthenticationException) as exc:
            await client.login()
    assert not isinstance(exc.value, InvalidCredentialsError)
    assert exc.value.code == 5000
    assert str(exc.value) == "Service unavailable"


def test_authentication_exception_defaults() -> None:
    """The message-only form used elsewhere keeps working."""
    exc = AuthenticationException("bad")
    assert str(exc) == "bad"
    assert exc.code is None


# -- bill dates ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [("May2026", (2026, 5)), ("Dec2025", (2025, 12)), ("jan 2024", (2024, 1))],
)
def test_bill_date_does_not_depend_on_locale(text, expected) -> None:
    """Month names are English whatever LC_TIME is set to."""
    parsed = utils._parse_bill_date(text)
    assert (parsed.year, parsed.month, parsed.day) == (*expected, 1)


@pytest.mark.parametrize("text", ["", "Foo2026", "May26", "2026May"])
def test_bill_date_rejects_garbage(text) -> None:
    """Unexpected text is a ValueError (wrapped into OgeroParseError by callers)."""
    with pytest.raises(ValueError, match="Unexpected bill date"):
        utils._parse_bill_date(text)


def test_version_is_exposed() -> None:
    """``pyogero.__version__`` reflects the installed metadata."""
    assert re.match(r"^\d+\.\d+\.\d+|^0\+unknown$", pyogero.__version__)
