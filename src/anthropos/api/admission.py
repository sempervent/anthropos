"""Bounded admission control for experiment runs."""

from __future__ import annotations

import asyncio


class AdmissionRejected(Exception):
    """No capacity to accept another experiment run."""


class AdmissionController:
    def __init__(self, max_concurrent: int, max_queued: int) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._max_queued = max_queued
        self._waiting = 0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            if self._semaphore.locked() and self._waiting >= self._max_queued:
                raise AdmissionRejected("experiment execution capacity saturated")
            self._waiting += 1
        await self._semaphore.acquire()
        async with self._lock:
            self._waiting -= 1

    def release(self) -> None:
        self._semaphore.release()