import anyio
import anyio.lowlevel
import pytest

from dre.budget.controller import BudgetController, BudgetExceeded, BudgetLimits


def limits(**kw: float) -> BudgetLimits:
    base = dict(
        queries=3,
        candidates=30,
        page_fetches=5,
        provider_requests=4,
        bytes=1000,
        browser_calls=0,
        evidence_tokens=1000,
        rounds=2,
        deadline_s=10.0,
        target_sources_min=1,
        target_sources_max=3,
    )
    base.update(kw)
    return BudgetLimits(**base)  # type: ignore[arg-type]


@pytest.mark.anyio
async def test_parallel_reservations_never_exceed_limit() -> None:
    b = BudgetController(limits(page_fetches=5))
    granted = []

    async def worker() -> None:
        await anyio.lowlevel.checkpoint()
        granted.append(b.try_reserve("page_fetches"))

    async with anyio.create_task_group() as tg:
        for _ in range(50):
            tg.start_soon(worker)
    assert sum(granted) == 5 and b.used["page_fetches"] == 5
    assert "page_fetches" in b.exhausted


def test_reserve_raises_and_reserve_up_to_partial() -> None:
    b = BudgetController(limits(queries=3))
    assert b.reserve_up_to("queries", 5) == 3
    with pytest.raises(BudgetExceeded):
        b.reserve("queries")


def test_deadline_blocks_reservations() -> None:
    b = BudgetController(limits(deadline_s=0.0))
    assert not b.try_reserve("queries") and "deadline" in b.exhausted


def test_bytes_and_cache_hits_accounted_separately() -> None:
    b = BudgetController(limits(bytes=100))
    assert b.charge_bytes(60) and not b.charge_bytes(60)
    b.record_cache_hit()
    assert b.cache_hits == 1 and b.used["provider_requests"] == 0


@pytest.mark.anyio
async def test_reg017_domain_limiter_evicts_idle_domains() -> None:
    """REG-017: one semaphore per domain was kept for the engine's lifetime (unbounded growth)."""
    from dre.retrieval.scheduler import DomainLimiter

    lim = DomainLimiter(2, max_idle=8)
    for i in range(100):
        lim.for_url(f"https://d{i}.example/x")
    assert len(lim._sems) <= 8
    held = lim.for_url("https://busy.example/")
    await held.acquire()  # in use while other domains come and go
    for i in range(100, 120):
        lim.for_url(f"https://d{i}.example/x")
    assert lim.for_url("https://busy.example/") is held  # in-use semaphores are never dropped
    held.release()


def test_cpu_budget_charge_and_global_stop() -> None:
    """REQ-BUD-004: a spent CPU budget refuses every further reservation (cooperative limit)."""
    b = BudgetController(limits(cpu_ms=100))
    assert b.charge_cpu(60) and not b.cpu_exhausted()
    assert b.try_reserve("page_fetches")
    assert not b.charge_cpu(50)
    assert b.cpu_exhausted() and "cpu_ms" in b.exhausted
    assert not b.try_reserve("page_fetches")
    assert b.charge_cpu(-5) is False  # negative measurements never refund
    assert b.cpu_used_ms == 110
