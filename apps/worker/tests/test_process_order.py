from uuid import UUID, uuid4

import pytest

from orders_worker.application.use_cases import ProcessOrder, ProcessOutcome
from orders_worker.domain.order import InvalidOrderMessageError, OrderStatus, parse_order_id


class InMemoryOrderRepository:
    def __init__(self, existing: set[UUID]) -> None:
        self.statuses: dict[UUID, OrderStatus] = {i: OrderStatus.PENDING for i in existing}

    async def update_status(self, order_id: UUID, status: OrderStatus) -> bool:
        if order_id not in self.statuses:
            return False
        self.statuses[order_id] = status
        return True


class RecordingWorkload:
    def __init__(self) -> None:
        self.performed: list[UUID] = []

    async def perform(self, order_id: UUID) -> None:
        self.performed.append(order_id)


async def test_process_order_marks_existing_order_processed() -> None:
    order_id = uuid4()
    orders = InMemoryOrderRepository({order_id})
    workload = RecordingWorkload()

    outcome = await ProcessOrder(orders, workload)(order_id)

    assert outcome is ProcessOutcome.PROCESSED
    assert orders.statuses[order_id] is OrderStatus.PROCESSED
    assert workload.performed == [order_id]


async def test_process_order_reports_unknown_order() -> None:
    outcome = await ProcessOrder(InMemoryOrderRepository(set()), RecordingWorkload())(uuid4())

    assert outcome is ProcessOutcome.NOT_FOUND


def test_parse_order_id_accepts_uuid_payload() -> None:
    order_id = uuid4()
    assert parse_order_id(f"{order_id}\n".encode()) == order_id


@pytest.mark.parametrize("payload", [b"", b"not-a-uuid", b"\xff\xfe"])
def test_parse_order_id_rejects_garbage(payload: bytes) -> None:
    with pytest.raises(InvalidOrderMessageError):
        parse_order_id(payload)
