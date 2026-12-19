# portable-k8s

[![security](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml/badge.svg)](https://github.com/MWismeck/portable-k8s/actions/workflows/security.yml)

**Same app, same chart, three clusters: local, GKE and EKS.** GKE → EKS migration in _to be measured_, without changing a single line of the application.

This is a portfolio lab, not a production system. Numbers show up here only after they are measured.

**Status:** phase 0 (repo, local cluster and security CI).

## Run locally

Prerequisites: Docker, [k3d](https://k3d.io), kubectl and make (tested on WSL2 with Ubuntu).

```bash
make up CLOUD=local       # creates the "portable" cluster: 1 server + 2 agents
make status               # nodes and pods
make destroy CLOUD=local  # deletes everything
```

Host port 8080 maps to port 80 of the cluster load balancer (used from phase 2 on).

## License

[MIT](LICENSE)
