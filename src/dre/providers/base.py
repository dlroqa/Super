"""Provider interface and registry (INV-005: interchangeable providers)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from dre.contracts.models import Freshness, SearchResult


class ProviderError(Exception):
    """Non-retryable provider failure (bad config, 4xx, malformed response)."""


@runtime_checkable
class SearchProvider(Protocol):
    name: str

    async def search(
        self,
        query: str,
        *,
        freshness: Freshness,
        language: str | None,
        region: str | None,
        limit: int,
        timeout_s: float,
    ) -> list[SearchResult]:
        """Return up to ``limit`` results. Raise RetryableError for transient failures."""
        ...

    async def aclose(self) -> None: ...


ProviderFactory = Callable[..., SearchProvider]


class ProviderRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, ProviderFactory] = {}

    def register(self, name: str, factory: ProviderFactory) -> None:
        if name in self._factories:
            raise ValueError(f"provider already registered: {name}")
        self._factories[name] = factory

    def names(self) -> list[str]:
        return sorted(self._factories)

    def create(self, name: str, **kwargs: object) -> SearchProvider:
        try:
            factory = self._factories[name]
        except KeyError as exc:
            raise ProviderError(f"unknown provider: {name}") from exc
        return factory(**kwargs)
