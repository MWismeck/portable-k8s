from uuid import UUID, uuid4

from orders_worker.adapters.messaging.rabbitmq import OrderMessageHandler
from orders_worker.application.use_cases import ProcessOutcome


class FakeMessage:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.message_id = "test"
        self.result: str | None = None

    async def ack(self) -> None:
        self.result = "ack"

    async def nack(self, requeue: bool = True) -> None:
        self.result = f"nack(requeue={requeue})"

    async def reject(self, requeue: bool = False) -> None:
        self.result = f"reject(requeue={requeue})"


class StubProcessOrder:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[UUID] = []

    async def __call__(self, order_id: UUID) -> ProcessOutcome:
        self.calls.append(order_id)
        if self.error:
            raise self.error
        return ProcessOutcome.PROCESSED


async def test_valid_message_is_processed_and_acked() -> None:
    order_id = uuid4()
    process = StubProcessOrder()
    message = FakeMessage(str(order_id).encode())

    await OrderMessageHandler(process)(message)  # type: ignore[arg-type]

    assert process.calls == [order_id]
    assert message.result == "ack"


async def test_malformed_message_is_rejected_without_requeue() -> None:
    process = StubProcessOrder()
    message = FakeMessage(b"garbage")

    await OrderMessageHandler(process)(message)  # type: ignore[arg-type]

    assert process.calls == []
    assert message.result == "reject(requeue=False)"


async def test_processing_failure_is_requeued() -> None:
    message = FakeMessage(str(uuid4()).encode())

    await OrderMessageHandler(StubProcessOrder(RuntimeError("db down")))(message)  # type: ignore[arg-type]

    assert message.result == "nack(requeue=True)"
