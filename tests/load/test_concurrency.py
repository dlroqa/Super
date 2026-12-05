"""Small deterministic concurrency check (full load testing is a Phase 6 milestone)."""

import anyio
import pytest

from tests.conftest import RELEASE_REQ


@pytest.mark.anyio
async def test_concurrent_requests_isolated_and_bounded(engine) -> None:  # type: ignore[no-untyped-def]
    results = []

    async def one(i: int) -> None:
        results.append(await engine.research(RELEASE_REQ, scope=f"t{i % 3}"))

    with anyio.fail_after(60):
        async with anyio.create_task_group() as tg:
            for i in range(12):
                tg.start_soon(one, i)
    assert len(results) == 12 and len({r.request_id for r in results}) == 12
    assert all(r.status.value == "COMPLETE" for r in results)
