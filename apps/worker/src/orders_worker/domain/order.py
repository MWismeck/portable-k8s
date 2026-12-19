from enum import StrEnum
from uuid import UUID


class OrderStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"


class InvalidOrderMessageError(ValueError):
    pass


def parse_order_id(payload: bytes) -> UUID:
    try:
        return UUID(payload.decode().strip())
    except (UnicodeDecodeError, ValueError) as exc:
        raise InvalidOrderMessageError(f"invalid order id payload: {payload[:64]!r}") from exc
