"""Exceptions for the Ogero module."""


class OgeroError(Exception):
    """Base error for Ogero."""


class AuthenticationException(OgeroError):
    """Authentication error for Ogero."""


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
