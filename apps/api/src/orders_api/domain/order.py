from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class OrderStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"


class InvalidOrderError(ValueError):
    pass


class OrderNotFoundError(LookupError):
    def __init__(self, order_id: UUID) -> None:
        super().__init__(f"order {order_id} not found")
        self.order_id = order_id


@dataclass(frozen=True, slots=True)
class Order:
    id: UUID
    item: str
    quantity: int
    status: OrderStatus
    created_at: datetime

    @classmethod
    def place(cls, item: str, quantity: int) -> Order:
        item = item.strip()
        if not item:
            raise InvalidOrderError("item must not be empty")
        if quantity < 1:
            raise InvalidOrderError("quantity must be at least 1")
        return cls(
            id=uuid4(),
            item=item,
            quantity=quantity,
            status=OrderStatus.PENDING,
            created_at=datetime.now(UTC),
        )
