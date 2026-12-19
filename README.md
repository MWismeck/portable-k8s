# portable-k8s

[![security](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml/badge.svg)](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml)
[![image](https://github.com/MWismeck/portable-k8s/actions/workflows/image.yml/badge.svg)](https://github.com/MWismeck/portable-k8s/actions/workflows/image.yml)

**Same app, same chart, three clusters: local, GKE and EKS.** GKE → EKS migration in _to be measured_, without changing a single line of the application.

This is a portfolio lab, not a production system. Numbers show up here only after they are measured.

**Status:** phase 1 (application and Helm chart on local k3d).

## Application

| Component | Role |
| --- | --- |
| `api` (FastAPI) | `POST /orders` stores a pending order in Postgres and publishes its id to RabbitMQ; `GET /orders/{id}`; `/healthz`, `/readyz`, `/metrics` |
| `worker` | Consumes the `orders` queue, simulates 200 ms of work and marks the order `processed`; `/healthz`, `/readyz`, `/metrics` |
| Postgres | CloudNativePG `Cluster` |
| RabbitMQ | RabbitMQ Cluster Operator `RabbitmqCluster` |

Both services follow Clean Architecture: `domain` → `application` (use cases and ports) → `adapters` (Postgres, RabbitMQ, HTTP) → a thin `main` that wires everything.

Images are multi-arch (amd64 and arm64), run as non-root and are published to GHCR tagged with the short commit SHA.

## Run locally

Prerequisites: Docker, [k3d](https://k3d.io), kubectl, helm, [uv](https://docs.astral.sh/uv/), jq and make (tested on WSL2 with Ubuntu).

```bash
make up CLOUD=local       # "portable" cluster: 1 server + 2 agents
make platform             # cert-manager, CloudNativePG, RabbitMQ Cluster Operator
make deploy CLOUD=local   # build images, import into k3d, helm upgrade --install
make smoke                # POST an order and wait until it is processed
make destroy CLOUD=local  # delete everything
```

Other targets: `make test` (unit tests), `make lint` (helm lint, kubeconform, trivy config), `make status`.

## License

[MIT](LICENSE)
