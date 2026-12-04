"""Shared pytest configuration."""

from __future__ import annotations

import inspect
from types import SimpleNamespace
from typing import Any

import aioresponses.core as _aioresponses_core
from aiohttp import ClientResponse

# aiohttp >= 3.14 requires a keyword-only ``stream_writer`` argument in
# ``ClientResponse.__init__``. aioresponses (<= 0.7.9) does not pass it yet, so
# build mocked responses with a stub ``stream_writer``. Remove this shim once an
# aioresponses release supports aiohttp 3.14.
if "stream_writer" in inspect.signature(ClientResponse.__init__).parameters:

    class _CompatClientResponse(ClientResponse):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            # Mocked responses are already "sent": the writer is None, so only
            # ``output_size`` is read from the stream writer.
            kwargs.setdefault("stream_writer", SimpleNamespace(output_size=0))
            super().__init__(*args, **kwargs)

    _aioresponses_core.ClientResponse = _CompatClientResponse  # type: ignore[misc]
