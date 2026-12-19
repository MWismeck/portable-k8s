from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from orders_worker.application.ports import DependencyCheck, OrderRepository, Workload
from orders_worker.domain.order import OrderStatus


class ProcessOutcome(StrEnum):
    PROCESSED = "processed"
    NOT_FOUND = "not_found"


@dataclass(frozen=True, slots=True)
class ProcessOrder:
    orders: OrderRepository
    workload: Workload

    async def __call__(self, order_id: UUID) -> ProcessOutcome:
        await self.workload.perform(order_id)
        updated = await self.orders.update_status(order_id, OrderStatus.PROCESSED)
        return ProcessOutcome.PROCESSED if updated else ProcessOutcome.NOT_FOUND


@dataclass(frozen=True, slots=True)
class CheckReadiness:
    checks: Sequence[DependencyCheck]

    async def __call__(self) -> dict[str, bool]:
        return {check.name: await check.is_healthy() for check in self.checks}
