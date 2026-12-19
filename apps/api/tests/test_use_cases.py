from uuid import uuid4

import pytest

from orders_api.application.use_cases import GetOrder, PlaceOrder
from orders_api.domain.order import InvalidOrderError, OrderNotFoundError, OrderStatus
from tests.fakes import InMemoryOrderRepository, RecordingPublisher


async def test_place_order_stores_pending_order_and_publishes_event(
    orders: InMemoryOrderRepository, events: RecordingPublisher
) -> None:
    order = await PlaceOrder(orders, events)("book", 2)

    assert order.status is OrderStatus.PENDING
    assert orders.orders[order.id] == order
    assert events.published == [order.id]


@pytest.mark.parametrize(("item", "quantity"), [("  ", 1), ("book", 0)])
async def test_place_order_rejects_invalid_input(
    orders: InMemoryOrderRepository, events: RecordingPublisher, item: str, quantity: int
) -> None:
    with pytest.raises(InvalidOrderError):
        await PlaceOrder(orders, events)(item, quantity)

    assert orders.orders == {}
    assert events.published == []


async def test_get_order_raises_when_missing(orders: InMemoryOrderRepository) -> None:
    with pytest.raises(OrderNotFoundError):
        await GetOrder(orders)(uuid4())
