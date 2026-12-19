from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg_pool import AsyncConnectionPool

from orders_api.adapters.http.routes import router
from orders_api.adapters.messaging.rabbitmq import RabbitMQOrderEventPublisher, connect as connect_rabbitmq
from orders_api.adapters.persistence.postgres import PostgresOrderRepository
from orders_api.application.use_cases import CheckReadiness, GetOrder, PlaceOrder, UseCases
from orders_api.config import Settings


@asynccontextmanager
async def _production_lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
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
    await orders.ensure_schema()
    events = RabbitMQOrderEventPublisher(connection, settings.queue_name)
    await events.setup()

    app.state.use_cases = UseCases(
        place_order=PlaceOrder(orders, events),
        get_order=GetOrder(orders),
        check_readiness=CheckReadiness([orders, events]),
    )
    try:
        yield
    finally:
        await connection.close()
        await pool.close()


def create_app(use_cases: UseCases | None = None) -> FastAPI:
    if use_cases is None:
        app = FastAPI(title="orders-api", lifespan=_production_lifespan)
    else:
        app = FastAPI(title="orders-api")
        app.state.use_cases = use_cases
    app.include_router(router)
    Instrumentator(excluded_handlers=["/healthz", "/readyz", "/metrics"]).instrument(app).expose(
        app, include_in_schema=False
    )
    return app
