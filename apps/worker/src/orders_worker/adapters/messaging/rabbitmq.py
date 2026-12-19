import asyncio
import logging

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustChannel, AbstractRobustConnection
from aio_pika.exceptions import AMQPConnectionError
from prometheus_client import Counter, Histogram

from orders_worker.application.use_cases import ProcessOrder
from orders_worker.domain.order import InvalidOrderMessageError, parse_order_id

logger = logging.getLogger(__name__)

MESSAGES = Counter("orders_messages_total", "Order messages handled", ["outcome"])
DURATION = Histogram("orders_processing_seconds", "Time spent processing one order")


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


class OrderMessageHandler:
    def __init__(self, process_order: ProcessOrder) -> None:
        self._process_order = process_order

    async def __call__(self, message: AbstractIncomingMessage) -> None:
        try:
            order_id = parse_order_id(message.body)
        except InvalidOrderMessageError:
            logger.warning("discarding malformed message %s", message.message_id)
            MESSAGES.labels(outcome="invalid").inc()
            await message.reject(requeue=False)
            return

        try:
            with DURATION.time():
                outcome = await self._process_order(order_id)
        except Exception:
            logger.exception("failed to process order %s", order_id)
            MESSAGES.labels(outcome="error").inc()
            await message.nack(requeue=True)
            return

        MESSAGES.labels(outcome=outcome.value).inc()
        await message.ack()


class RabbitMQOrderConsumer:
    name = "rabbitmq"

    def __init__(
        self,
        connection: AbstractRobustConnection,
        queue_name: str,
        handler: OrderMessageHandler,
        prefetch: int,
    ) -> None:
        self._connection = connection
        self._queue_name = queue_name
        self._handler = handler
        self._prefetch = prefetch
        self._channel: AbstractRobustChannel | None = None

    async def start(self) -> None:
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=self._prefetch)
        queue = await self._channel.declare_queue(self._queue_name, durable=True)
        await queue.consume(self._handler)

    async def is_healthy(self) -> bool:
        return (
            not self._connection.is_closed
            and self._channel is not None
            and not self._channel.is_closed
        )
