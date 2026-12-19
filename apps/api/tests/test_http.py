from uuid import uuid4

from fastapi.testclient import TestClient

from tests.fakes import InMemoryOrderRepository, RecordingPublisher


def test_post_order_returns_201_and_publishes(
    client: TestClient, events: RecordingPublisher
) -> None:
    response = client.post("/orders", json={"item": "book", "quantity": 1})

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert [str(order_id) for order_id in events.published] == [body["id"]]


def test_get_order_roundtrip(client: TestClient) -> None:
    created = client.post("/orders", json={"item": "book", "quantity": 3}).json()

    response = client.get(f"/orders/{created['id']}")

    assert response.status_code == 200
    assert response.json()["quantity"] == 3


def test_get_unknown_order_returns_404(client: TestClient) -> None:
    assert client.get(f"/orders/{uuid4()}").status_code == 404


def test_invalid_payload_returns_422(client: TestClient) -> None:
    assert client.post("/orders", json={"item": "book", "quantity": 0}).status_code == 422


def test_readyz_reflects_dependencies(
    client: TestClient, orders: InMemoryOrderRepository
) -> None:
    assert client.get("/readyz").status_code == 200

    orders.healthy = False
    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {"postgres": False, "rabbitmq": True}


def test_metrics_exposed(client: TestClient) -> None:
    client.post("/orders", json={"item": "book", "quantity": 1})

    response = client.get("/metrics")

    assert response.status_code == 200
    assert 'handler="/orders"' in response.text
