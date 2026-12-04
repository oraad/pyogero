# Changelog

## Unreleased

- Development/CI: the release workflow publishes in the same run that creates the tag (a tag created with the workflow token never started a separate publish run, so 0.15.0 had to be published by pushing the tag by hand), skips PyPI files that already exist, and `actionlint` was used to check the workflows.

## 0.15.0

- Python 3.14: use deferred annotations (dropped `from __future__ import annotations`), a `type` alias for `Content`, `@dataclass(slots=True)` result types, `Self` for `BillAmount.parse`, and module loggers instead of the root logger (the library no longer calls `logging.debug`, which could install a root handler). Tested on the free-threaded `3.14t` build.
- Add request timeouts (`timeout=`, default 30 s) to both clients; timeouts raise `OgeroCommunicationError`.
- Add `SessionExpiredError` and `ReauthenticationFailedError`, both subclasses of `AuthenticationException`, so callers can tell a replaced session from rejected credentials without comparing messages.
- Malformed login responses, error responses and scraped pages now raise `OgeroParseError` instead of `KeyError`/`ValueError`/`JSONDecodeError`.
- `AuthenticationException` now carries Ogero's error `code`, and wrong credentials (code `2002`) raise the new `InvalidCredentialsError` subclass, so callers can tell them from other rejections such as outages.
- Bill dates (`May2026`) are parsed without `strptime("%b")`, so they no longer depend on the process locale. Add `pyogero.__version__`.
- The async client serializes `login()` and requests with a lock (Ogero allows one session per account).
- Development/CI: new **Prepare release** workflow (bumps the version and changelog and opens the release pull request; merging it releases) and a changelog-based release body.
- Development/CI: upgrade locked dependencies (aiohttp 3.14, pydantic 2.14, ruff 0.17.6, ...), bump `astral-sh/setup-uv` to v10, harden workflows (least-privilege permissions, timeouts, concurrency, Python 3.14, 3.14t and 3.15 test matrix), group Dependabot updates, and lint for Python 3.14 (`ruff` `target-version` was still `py312` although `requires-python` is `>=3.14`).

## 0.14.3

- Fix `OverflowError` raised when the My Ogero portal reports the total quota as `Unlimited`. `ConsumptionInfo.quota` is now a `float` and parses to `inf` for unlimited plans instead of failing to convert to `int`.

## 0.14.2

- Fix consumption parsing when the My Ogero portal splits values across multiple `<span>` tags or inserts whitespace text nodes between spans.
- Raise `OgeroParseError` when the consumption grid is missing from the HTML response.
- Replace inline test HTML with redacted live-shaped fixtures (`tests/fixtures/`).
- `Account.__str__` uses `Internet#` instead of `DSL#`.

## 0.14.1

- Remove `upload` and `download` from `ConsumptionInfo` and consumption parsing; the My Ogero portal no longer exposes these fields.

## 0.14.0

- Remove dependency upper pins (align with Home Assistant constraint ranges).
- Development tooling switched from Pipenv to [uv](https://docs.astral.sh/uv/) (`uv.lock`, `[dependency-groups]` in `pyproject.toml`).
- CI and devcontainer use Python 3.14.
- GitHub Actions modernized: pinned action SHAs, composite `setup-uv`, unified `ci.yml` and `release.yml` (auto-tag on `main` when missing, publish on `v*` tag push).

## 0.13.0

- Add PEP 561 `py.typed` marker for type checkers.
- **Breaking:** `pyogero.asyncio.Ogero` requires an injected `aiohttp.ClientSession`; it no longer creates its own session. Pass `async with aiohttp.ClientSession() as session:` (or Home Assistant `async_get_clientsession(hass)`).

## 0.12.0

- Development tooling switched from Poetry to Pipenv (`Pipfile`, committed `Pipfile.lock`, PEP 621 `pyproject.toml`, `python -m build` for releases).
- Fix async client reading the HTTP response body twice (empty parse after auth check).
- Add shared `_client` module for sync/async orchestration.
- Raise `OgeroCommunicationError` for network and HTTP error responses.
- Raise `OgeroParseError` when dashboard or bill HTML cannot be parsed.
- Raise `AuthenticationException` when re-login retries are exhausted (instead of returning `None`).
- Expand unit tests for `_http`, parsers, communication errors, and async body-read regression.
- Export `OgeroCommunicationError`, `OgeroParseError`, and bill types from `pyogero.asyncio`.

## 0.11.0

- Shared HTTP helpers, dataclass types, and structured exceptions.
- Refactored sync and async clients.
