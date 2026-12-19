from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from orders_api.application.use_cases import UseCases
from orders_api.domain.order import InvalidOrderError, Order, OrderNotFoundError


class PlaceOrderRequest(BaseModel):
    item: str = Field(min_length=1, max_length=200)
    quantity: int = Field(ge=1, le=1000)


class OrderResponse(BaseModel):
    id: UUID
    item: str
    quantity: int
    status: str
    created_at: datetime

    @classmethod
    def from_domain(cls, order: Order) -> "OrderResponse":
        return cls(
            id=order.id,
            item=order.item,
            quantity=order.quantity,
            status=order.status.value,
            created_at=order.created_at,
        )


router = APIRouter()


def _use_cases(request: Request) -> UseCases:
    return request.app.state.use_cases


@router.post("/orders", status_code=status.HTTP_201_CREATED, response_model=OrderResponse)
async def place_order(body: PlaceOrderRequest, request: Request) -> OrderResponse:
    try:
        order = await _use_cases(request).place_order(body.item, body.quantity)
    except InvalidOrderError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return OrderResponse.from_domain(order)


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: UUID, request: Request) -> OrderResponse:
    try:
        order = await _use_cases(request).get_order(order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return OrderResponse.from_domain(order)


@router.get("/healthz", include_in_schema=False)
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz", include_in_schema=False)
async def readyz(request: Request, response: Response) -> dict[str, bool]:
    checks = await _use_cases(request).check_readiness()
    if not all(checks.values()):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return checks
