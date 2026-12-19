from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from orders_worker.domain.order import OrderStatus


class PostgresOrderRepository:
    name = "postgres"

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def update_status(self, order_id: UUID, status: OrderStatus) -> bool:
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s",
                (status.value, order_id),
            )
            return cur.rowcount == 1

    async def is_healthy(self) -> bool:
        try:
            async with self._pool.connection(timeout=2) as conn:
                await conn.execute("SELECT 1")
        except Exception:
            return False
        return True
