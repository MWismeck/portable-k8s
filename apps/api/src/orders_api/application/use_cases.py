from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from orders_api.application.ports import DependencyCheck, OrderEventPublisher, OrderRepository
from orders_api.domain.order import Order, OrderNotFoundError


@dataclass(frozen=True, slots=True)
class PlaceOrder:
    orders: OrderRepository
    events: OrderEventPublisher

    async def __call__(self, item: str, quantity: int) -> Order:
        order = Order.place(item, quantity)
        await self.orders.add(order)
        await self.events.order_placed(order.id)
        return order


@dataclass(frozen=True, slots=True)
class GetOrder:
    orders: OrderRepository

    async def __call__(self, order_id: UUID) -> Order:
        order = await self.orders.get(order_id)
        if order is None:
            raise OrderNotFoundError(order_id)
        return order


@dataclass(frozen=True, slots=True)
class CheckReadiness:
    checks: Sequence[DependencyCheck]

    async def __call__(self) -> dict[str, bool]:
        return {check.name: await check.is_healthy() for check in self.checks}


@dataclass(frozen=True, slots=True)
class UseCases:
    place_order: PlaceOrder
    get_order: GetOrder
    check_readiness: CheckReadiness
