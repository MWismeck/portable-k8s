from typing import Protocol
from uuid import UUID

from orders_api.domain.order import Order


class OrderRepository(Protocol):
    async def add(self, order: Order) -> None: ...

    async def get(self, order_id: UUID) -> Order | None: ...


class OrderEventPublisher(Protocol):
    async def order_placed(self, order_id: UUID) -> None: ...


class DependencyCheck(Protocol):
    name: str

    async def is_healthy(self) -> bool: ...
