"""Batched, retrying delivery of events to PostHog's /batch endpoint.

Kept free of Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

MAX_QUEUE = 10_000
MAX_BATCH = 100


class PostHogSender:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        api_key: str,
        max_queue: int = MAX_QUEUE,
        max_batch: int = MAX_BATCH,
    ) -> None:
        self._session = session
        self._url = f"{host.rstrip('/')}/batch/"
        self._api_key = api_key
        self._max_batch = max_batch
        self._queue: deque[dict[str, Any]] = deque(maxlen=max_queue)
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self.sent = 0
        self.dropped = 0
        self.failures = 0
        self.last_error: str | None = None

    @property
    def queued(self) -> int:
        return len(self._queue)

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def enqueue(self, event: dict[str, Any]) -> None:
        if len(self._queue) == self._queue.maxlen:
            # deque drops the oldest event on append; count it.
            self.dropped += 1
        self._queue.append(event)

    async def flush(self) -> None:
        """Send everything queued. On failure, keep the rest for the next flush."""
        async with self._lock:
            while self._queue:
                batch = [self._queue[i] for i in range(min(self._max_batch, len(self._queue)))]
                try:
                    async with self._session.post(
                        self._url,
                        json={"api_key": self._api_key, "batch": batch},
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as resp:
                        if resp.status >= 400:
                            body = await resp.text()
                            raise RuntimeError(f"HTTP {resp.status}: {body[:200]}")
                except Exception as err:  # noqa: BLE001 - any failure means retry later
                    self.failures += 1
                    self.last_error = str(err) or type(err).__name__
                    _LOGGER.warning("Sending %d events to PostHog failed: %s", len(batch), self.last_error)
                    break
                for _ in batch:
                    self._queue.popleft()
                self.sent += len(batch)
                self.last_error = None
        for listener in list(self._listeners):
            listener()
