# portable-k8s

[![security](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml/badge.svg)](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml)
[![image](https://github.com/MWismeck/portable-k8s/actions/workflows/image.yml/badge.svg)](https://github.com/MWismeck/portable-k8s/actions/workflows/image.yml)

**Same app, same chart, three clusters: local, GKE and EKS.** GKE → EKS migration in _to be measured_, without changing a single line of the application.

This is a portfolio lab, not a production system. Numbers show up here only after they are measured.

**Status:** phase 2 (platform through GitOps on local k3d).

## Application

| Component | Role |
| --- | --- |
| `api` (FastAPI) | `POST /orders` stores a pending order in Postgres and publishes its id to RabbitMQ; `GET /orders/{id}`; `/healthz`, `/readyz`, `/metrics` |
| `worker` | Consumes the `orders` queue, simulates 200 ms of work and marks the order `processed`; `/healthz`, `/readyz`, `/metrics` |
| Postgres | CloudNativePG `Cluster` |
| RabbitMQ | RabbitMQ Cluster Operator `RabbitmqCluster` |

Both services follow Clean Architecture: `domain` → `application` (use cases and ports) → `adapters` (Postgres, RabbitMQ, HTTP) → a thin `main` that wires everything.

Images are multi-arch (amd64 and arm64), run as non-root and are published to GHCR tagged with the short commit SHA.

## Platform

Each cluster runs its own Argo CD. `make bootstrap` installs it and applies a root app-of-apps that reads `gitops/clusters/<cloud>/`: the shared add-ons in `gitops/platform/` plus the `orders` chart with that cloud's values file. Sync waves bring them up in order:

| Wave | Applications |
| --- | --- |
| -3 | cert-manager, Sealed Secrets |
| -2 | Envoy Gateway (Gateway API), CloudNativePG, RabbitMQ Cluster Operator, KEDA |
| -1 | `platform-config`: `envoy` GatewayClass and SealedSecrets |
| 0 | kube-prometheus-stack (Prometheus, Grafana) |
| 1 | `orders`: API, worker, Postgres, RabbitMQ, Gateway and HTTPRoute |

Chart versions are pinned in each Application. The app images are pinned in `charts/orders/values.yaml` by short commit SHA.

Secrets are committed only as SealedSecrets. Every cluster shares one sealing key, kept outside the repo; only its public certificate is committed, so sealing works offline:

```bash
kubectl create secret generic NAME -n NAMESPACE --from-literal=KEY=VALUE --dry-run=client -o yaml \
  | kubeseal --cert platform/sealed-secrets/cert.pem --format yaml > platform/config/NAME.sealed.yaml
```

## Run locally

Prerequisites: Docker with about 8 GB of RAM, [k3d](https://k3d.io), kubectl, helm, [kubeseal](https://github.com/bitnami/sealed-secrets), [uv](https://docs.astral.sh/uv/), jq, openssl and make (tested on WSL2 with Ubuntu).

```bash
make sealing-key              # once: key pair in ~/.config/portable-k8s (a new key means resealing)
make up CLOUD=local           # "portable" cluster: 1 server + 2 agents
make bootstrap CLOUD=local    # Argo CD + root app; waits until every Application is Healthy
make smoke                    # POST an order through the Gateway on http://localhost:8080
make destroy CLOUD=local      # delete everything
```

`make bootstrap REVISION=<branch>` makes Argo CD follow a pushed branch instead of `main`.

Other targets: `make argocd` (UI on :8081), `make grafana` (Grafana on :3000), `make test` (unit tests), `make lint` (helm lint, kubeconform, trivy config), `make status`.

## License

[MIT](LICENSE)
