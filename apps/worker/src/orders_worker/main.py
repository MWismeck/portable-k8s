import asyncio
import logging
import signal

from psycopg_pool import AsyncConnectionPool

from orders_worker.adapters.http.probes import ProbeServer
from orders_worker.adapters.messaging.rabbitmq import (
    OrderMessageHandler,
    RabbitMQOrderConsumer,
    connect as connect_rabbitmq,
)
from orders_worker.adapters.persistence.postgres import PostgresOrderRepository
from orders_worker.adapters.workload.simulated import SimulatedWorkload
from orders_worker.application.use_cases import CheckReadiness, ProcessOrder
from orders_worker.config import Settings


async def run(settings: Settings) -> None:
    pool = AsyncConnectionPool(
        settings.database_url.get_secret_value(),
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        open=False,
    )
    await pool.open(wait=True, timeout=settings.startup_timeout_seconds)
    connection = await connect_rabbitmq(
        host=settings.rabbitmq_host,
        port=settings.rabbitmq_port,
        login=settings.rabbitmq_username,
        password=settings.rabbitmq_password.get_secret_value(),
        timeout=settings.startup_timeout_seconds,
    )

    orders = PostgresOrderRepository(pool)
    process_order = ProcessOrder(orders, SimulatedWorkload(settings.work_duration_ms / 1000))
    consumer = RabbitMQOrderConsumer(
        connection, settings.queue_name, OrderMessageHandler(process_order), settings.prefetch
    )
    probes = ProbeServer(CheckReadiness([orders, consumer]), settings.probe_port)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    await probes.start()
    await consumer.start()
    try:
        await stop.wait()
    finally:
        await connection.close()
        await probes.stop()
        await pool.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(run(Settings()))


if __name__ == "__main__":
    main()
