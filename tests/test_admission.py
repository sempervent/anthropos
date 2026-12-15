"""Admission control for experiment execution."""

from __future__ import annotations

import asyncio

import pytest

from anthropos.api.admission import AdmissionController, AdmissionRejected


@pytest.mark.asyncio
async def test_rejects_when_concurrent_and_queue_saturated() -> None:
    ctrl = AdmissionController(max_concurrent=1, max_queued=0)
    await ctrl.acquire()

    with pytest.raises(AdmissionRejected):
        await ctrl.acquire()

    ctrl.release()


@pytest.mark.asyncio
async def test_allows_queued_waiters_within_bound() -> None:
    ctrl = AdmissionController(max_concurrent=1, max_queued=2)
    await ctrl.acquire()

    started = asyncio.Event()
    proceed = asyncio.Event()

    async def waiter() -> None:
        await ctrl.acquire()
        started.set()
        await proceed.wait()
        ctrl.release()

    tasks = [asyncio.create_task(waiter()), asyncio.create_task(waiter())]
    await asyncio.sleep(0.05)
    assert not started.is_set()

    ctrl.release()
    await asyncio.wait_for(started.wait(), timeout=2.0)
    proceed.set()
    await asyncio.gather(*tasks)