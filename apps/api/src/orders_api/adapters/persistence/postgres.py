from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from orders_api.domain.order import Order, OrderStatus

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id          uuid PRIMARY KEY,
    item        text NOT NULL,
    quantity    integer NOT NULL CHECK (quantity > 0),
    status      text NOT NULL,
    created_at  timestamptz NOT NULL,
    updated_at  timestamptz NOT NULL
)
"""


class PostgresOrderRepository:
    name = "postgres"

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def ensure_schema(self) -> None:
        async with self._pool.connection() as conn:
            await conn.execute(SCHEMA)

    async def add(self, order: Order) -> None:
        async with self._pool.connection() as conn:
            await conn.execute(
                "INSERT INTO orders (id, item, quantity, status, created_at, updated_at) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (order.id, order.item, order.quantity, order.status.value, order.created_at, order.created_at),
            )

    async def get(self, order_id: UUID) -> Order | None:
        async with self._pool.connection() as conn:
            cur = conn.cursor(row_factory=dict_row)
            await cur.execute(
                "SELECT id, item, quantity, status, created_at FROM orders WHERE id = %s",
                (order_id,),
            )
            row = await cur.fetchone()
        if row is None:
            return None
        return Order(
            id=row["id"],
            item=row["item"],
            quantity=row["quantity"],
            status=OrderStatus(row["status"]),
            created_at=row["created_at"],
        )

    async def is_healthy(self) -> bool:
        try:
            async with self._pool.connection(timeout=2) as conn:
                await conn.execute("SELECT 1")
        except Exception:
            return False
        return True
