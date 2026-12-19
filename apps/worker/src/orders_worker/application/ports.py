from typing import Protocol
from uuid import UUID

from orders_worker.domain.order import OrderStatus


class OrderRepository(Protocol):
    async def update_status(self, order_id: UUID, status: OrderStatus) -> bool: ...


class Workload(Protocol):
    async def perform(self, order_id: UUID) -> None: ...


class DependencyCheck(Protocol):
    name: str

    async def is_healthy(self) -> bool: ...
