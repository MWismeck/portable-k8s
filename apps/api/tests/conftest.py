import pytest
from fastapi.testclient import TestClient

from orders_api.main import create_app
from tests.fakes import InMemoryOrderRepository, RecordingPublisher, build_use_cases


@pytest.fixture
def orders() -> InMemoryOrderRepository:
    return InMemoryOrderRepository()


@pytest.fixture
def events() -> RecordingPublisher:
    return RecordingPublisher()


@pytest.fixture
def client(orders: InMemoryOrderRepository, events: RecordingPublisher) -> TestClient:
    return TestClient(create_app(build_use_cases(orders, events)))
