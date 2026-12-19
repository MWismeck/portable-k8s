import asyncio
from uuid import UUID

import aio_pika
from aio_pika.abc import AbstractRobustChannel, AbstractRobustConnection
from aio_pika.exceptions import AMQPConnectionError


async def connect(
    host: str, port: int, login: str, password: str, timeout: float
) -> AbstractRobustConnection:
    deadline = asyncio.get_running_loop().time() + timeout
    delay = 1.0
    while True:
        try:
            return await aio_pika.connect_robust(
                host=host, port=port, login=login, password=password, timeout=10
            )
        except (AMQPConnectionError, OSError):
            if asyncio.get_running_loop().time() + delay > deadline:
                raise
            await asyncio.sleep(delay)
            delay = min(delay * 2, 10.0)


class RabbitMQOrderEventPublisher:
    name = "rabbitmq"

    def __init__(self, connection: AbstractRobustConnection, queue_name: str) -> None:
        self._connection = connection
        self._queue_name = queue_name
        self._channel: AbstractRobustChannel | None = None

    async def setup(self) -> None:
        self._channel = await self._connection.channel(publisher_confirms=True)
        await self._channel.declare_queue(self._queue_name, durable=True)

    async def order_placed(self, order_id: UUID) -> None:
        if self._channel is None:
            raise RuntimeError("publisher not set up")
        message = aio_pika.Message(
            body=str(order_id).encode(),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            content_type="text/plain",
        )
        await self._channel.default_exchange.publish(message, routing_key=self._queue_name)

    async def is_healthy(self) -> bool:
        return (
            not self._connection.is_closed
            and self._channel is not None
            and not self._channel.is_closed
        )
