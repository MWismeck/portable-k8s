from uuid import UUID

from orders_api.application.use_cases import CheckReadiness, GetOrder, PlaceOrder, UseCases
from orders_api.domain.order import Order


class InMemoryOrderRepository:
    name = "postgres"

    def __init__(self) -> None:
        self.orders: dict[UUID, Order] = {}
        self.healthy = True

    async def add(self, order: Order) -> None:
        self.orders[order.id] = order

    async def get(self, order_id: UUID) -> Order | None:
        return self.orders.get(order_id)

    async def is_healthy(self) -> bool:
        return self.healthy


class RecordingPublisher:
    name = "rabbitmq"

    def __init__(self) -> None:
        self.published: list[UUID] = []
        self.healthy = True

    async def order_placed(self, order_id: UUID) -> None:
        self.published.append(order_id)

    async def is_healthy(self) -> bool:
        return self.healthy


def build_use_cases(
    orders: InMemoryOrderRepository, events: RecordingPublisher
) -> UseCases:
    return UseCases(
        place_order=PlaceOrder(orders, events),
        get_order=GetOrder(orders),
        check_readiness=CheckReadiness([orders, events]),
    )
