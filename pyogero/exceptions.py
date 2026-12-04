"""Exceptions for the Ogero module."""


class OgeroError(Exception):
    """Base error for Ogero."""


class AuthenticationException(OgeroError):
    """Authentication error for Ogero.

    ``code`` is the error code Ogero sent with a rejected login, when it sent one.
    """

    def __init__(self, message: str = "", *, code: str | int | None = None) -> None:
        super().__init__(message)
        self.code = code


class InvalidCredentialsError(AuthenticationException):
    """Ogero rejected the username/password combination."""


class SessionExpiredError(AuthenticationException):
    """The session is no longer valid, e.g. a login elsewhere replaced it.

    Ogero allows one session per account. The client logs in again and retries
    once; this is only visible to callers when that is not possible.
    """


class ReauthenticationFailedError(AuthenticationException):
    """A fresh login succeeded but the new session was rejected again.

    This usually means another client keeps logging in to the same account. It
    is not evidence of wrong credentials, which raise ``AuthenticationException``
    from the login itself.
    """


class OgeroCommunicationError(OgeroError):
    """Communication error when contacting Ogero."""


class OgeroParseError(OgeroError):
    """Error parsing Ogero HTML or JSON responses."""
