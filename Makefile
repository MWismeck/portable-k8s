SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

CLOUD ?= local
CLUSTER_NAME := portable
K3D_CONFIG := infra/local/k3d.yaml

.PHONY: help up destroy status

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

up: ## Create the cluster (CLOUD=local|gke|eks)
ifeq ($(CLOUD),local)
	@if k3d cluster list $(CLUSTER_NAME) >/dev/null 2>&1; then \
		echo "Cluster $(CLUSTER_NAME) already exists."; \
	else \
		k3d cluster create --config $(K3D_CONFIG); \
	fi
	kubectl wait --for=condition=Ready nodes --all --timeout=180s
	kubectl get nodes
else ifeq ($(CLOUD),gke)
	@echo "CLOUD=gke: available in phase 4"
else ifeq ($(CLOUD),eks)
	@echo "CLOUD=eks: available in phase 5"
else
	$(error Invalid CLOUD: $(CLOUD). Use local, gke or eks)
endif

destroy: ## Delete the cluster (CLOUD=local|gke|eks)
ifeq ($(CLOUD),local)
	k3d cluster delete $(CLUSTER_NAME)
else ifeq ($(CLOUD),gke)
	@echo "CLOUD=gke: available in phase 4"
else ifeq ($(CLOUD),eks)
	@echo "CLOUD=eks: available in phase 5"
else
	$(error Invalid CLOUD: $(CLOUD). Use local, gke or eks)
endif

status: ## Show nodes and pods of the current cluster
	kubectl get nodes -o wide
	kubectl get pods -A
