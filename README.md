# pyOgero: Ogero API Python module

[![PyPI Latest Release](https://img.shields.io/pypi/v/pyogero)](https://pypi.org/project/pyogero/)
[![Package Status](https://img.shields.io/pypi/status/pyogero)](https://pypi.org/project/pyogero/)
[![GitHub branch checks state](https://img.shields.io/github/checks-status/oraad/pyogero/main)](https://github.com/oraad/pyogero/)
[![License](https://img.shields.io/pypi/l/pyogero)](https://github.com/oraad/pyogero/blob/main/LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000)](https://github.com/psf/black)

Ogero does not currently provide a rest api to access it services,
therefore this module web scrap the mobile version of the pages to collect data.

## Async client

The async client (`pyogero.asyncio.Ogero`) requires an injected `aiohttp.ClientSession` (for example from Home Assistant `async_get_clientsession(hass)`):

```python
import aiohttp
from pyogero.asyncio import Ogero

async with aiohttp.ClientSession() as session:
    client = Ogero("user", "pass", session=session)
    await client.login()
```

## Python support

Python **3.14 or newer** (`requires-python = ">=3.14"`). The package is typed (`py.typed`) and tested on the standard build and the free-threaded `3.14t` build.

- Every request has a timeout (`timeout=`, default 30 s). A timeout raises `OgeroCommunicationError`.
- Ogero allows **one session per account**: a login from the website or the app ends the client's session. The client logs in again and retries once. The async client serializes its calls, so use one client per login and do not share it between accounts; the sync client is not thread-safe.

## Errors

All exceptions derive from `OgeroError`.

| Exception | Meaning |
| --- | --- |
| `AuthenticationException` | Login rejected. `exc.code` is the error code Ogero sent, when there was one. |
| `InvalidCredentialsError` | Subclass of `AuthenticationException`: Ogero said the username/password combination is wrong (code `2002`). |
| `SessionExpiredError` | Subclass of `AuthenticationException`: the session is no longer valid. Handled internally by logging in again. |
| `ReauthenticationFailedError` | Subclass of `AuthenticationException`: the login worked but the new session was rejected again, usually because another client keeps logging in. It is not evidence of wrong credentials. |
| `OgeroCommunicationError` | Network error, timeout, or an HTTP error status. |
| `OgeroParseError` | Unexpected page or payload (maintenance page, changed layout, malformed JSON). |

## Home Assistant compatibility

Runtime dependency versions are capped at the versions used by [Home Assistant 2026.3.2](https://github.com/home-assistant/core/blob/2026.3.2/homeassistant/package_constraints.txt) (`requests`, `aiohttp`, `beautifulsoup4`, `pydantic`). To install exact pins in a virtual environment:

```bash
pip install -e . -c constraints-home-assistant-2026.3.2.txt
```

## Development

This project uses [uv](https://docs.astral.sh/uv/) for dependencies and a PEP 621 `pyproject.toml` for package metadata. Python **3.14** is used for CI and local development (see `.python-version`).

```bash
uv sync --group dev
uv run pytest tests/ -m "not integration"
uv run ruff check .
uv run ruff format .
```

To match Home Assistant pins after syncing dev dependencies:

```bash
uv sync --group dev
uv pip install -c constraints-home-assistant-2026.3.2.txt -e .
```

Build release artifacts with `uv run python -m build` (requires dev dependencies).

### Releasing

Releases are made by the pipeline:

1. Add user-facing notes under `## Unreleased` in `CHANGELOG.md` as you change things.
2. Run **Actions → Prepare release** (optionally choosing `patch`, `minor` or `major`; `auto` infers it from the commit subjects since the last tag: `feat` means minor, a `!` or `BREAKING CHANGE` means major, otherwise patch, and 0.x never jumps to 1.0.0 by itself). It bumps `pyproject.toml` and `uv.lock`, moves the Unreleased entries under the new version, runs the checks and opens a `Release vX.Y.Z` pull request.
3. Merge that pull request. The **Release** workflow re-runs the checks, tags `vX.Y.Z`, builds, creates the GitHub release (its notes are the changelog section) and publishes to PyPI with the `PYPI_TOKEN` secret, all in the same run. Pushing a `vX.Y.Z` tag by hand also publishes.

The **CI** run GitHub shows on the release pull request has no jobs and is marked failed: it is started by the workflow token, which cannot run jobs. The checks already ran inside **Prepare release**, and CI runs again on `main` after the merge.

`tools/release.py` holds the version and changelog logic and is covered by `tests/test_release_script.py`.

## Releasing

1. Bump `version` in `pyproject.toml` and document changes in `CHANGELOG.md`.
2. Merge to `main`. CI runs on push; the Release workflow then runs tests and creates tag `vX.Y.Z` if that tag does not exist yet.
3. Pushing the new tag triggers the publish job (GitHub release + PyPI). Re-pushing `main` without a version bump does not re-release because the tag already exists.
4. You can also run the **Release** workflow manually via `workflow_dispatch` to re-run pre-release checks.

### PyPI publishing

CI publishes with [trusted publishing](https://docs.pypi.org/trusted-publishers/) (OIDC) when the PyPI project is linked to this GitHub repository. The workflow also supports `PYPI_TOKEN` in repository secrets as a fallback if trusted publishing is not configured yet.
