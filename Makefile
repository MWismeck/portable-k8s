SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

CLOUD ?= local
CLUSTER_NAME := portable
K3D_CONFIG := infra/local/k3d.yaml
NAMESPACE := orders
RELEASE := orders
CHART := charts/orders
IMAGE_REGISTRY := ghcr.io/mwismeck/portable-k8s
IMAGE_TAG ?= $(shell git rev-parse --short HEAD)$(shell test -z "$$(git status --porcelain)" || echo -dirty)
APPS := api worker

CERT_MANAGER_VERSION := v1.22.0
CNPG_CHART_VERSION := 0.30.0
RABBITMQ_OPERATOR_VERSION := v2.23.3
KUBECONFORM_SCHEMAS := -schema-location default \
	-schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json'

.PHONY: help up destroy status platform build deploy test lint smoke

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

# Replaced by Argo CD in phase 2.
platform: ## Install cert-manager, CloudNativePG and RabbitMQ Cluster Operator
	helm upgrade --install cert-manager oci://quay.io/jetstack/charts/cert-manager --version $(CERT_MANAGER_VERSION) \
		--namespace cert-manager --create-namespace --set crds.enabled=true --wait
	helm repo add cnpg https://cloudnative-pg.github.io/charts --force-update >/dev/null
	helm upgrade --install cnpg cnpg/cloudnative-pg --version $(CNPG_CHART_VERSION) \
		--namespace cnpg-system --create-namespace --wait
	kubectl apply -f https://github.com/rabbitmq/cluster-operator/releases/download/$(RABBITMQ_OPERATOR_VERSION)/cluster-operator.yml
	kubectl -n rabbitmq-system rollout status deployment/rabbitmq-cluster-operator --timeout=180s

build: ## Build the app images tagged with the short commit SHA
	@for app in $(APPS); do \
		docker build -t $(IMAGE_REGISTRY)/$$app:$(IMAGE_TAG) apps/$$app; \
	done

deploy: build ## Build, load images and install the chart (CLOUD=local)
ifeq ($(CLOUD),local)
	k3d image import -c $(CLUSTER_NAME) $(foreach app,$(APPS),$(IMAGE_REGISTRY)/$(app):$(IMAGE_TAG))
endif
	helm upgrade --install $(RELEASE) $(CHART) \
		--namespace $(NAMESPACE) --create-namespace \
		-f $(CHART)/values.yaml -f $(CHART)/values-$(CLOUD).yaml \
		--set api.image.tag=$(IMAGE_TAG) --set worker.image.tag=$(IMAGE_TAG) \
		--wait --timeout 6m

test: ## Run the unit tests of every app
	@for app in $(APPS); do (cd apps/$$app && uv run --frozen pytest -q); done

lint: ## helm lint, kubeconform and trivy config
	helm lint $(CHART) -f $(CHART)/values-$(CLOUD).yaml --set api.image.tag=lint --set worker.image.tag=lint
	@rendered=$$(mktemp -d); trap 'rm -rf "$$rendered"' EXIT; \
	helm template $(RELEASE) $(CHART) -f $(CHART)/values-$(CLOUD).yaml \
		--set api.image.tag=lint --set worker.image.tag=lint > "$$rendered/orders.yaml"; \
	kubeconform -strict -summary $(KUBECONFORM_SCHEMAS) "$$rendered/orders.yaml"; \
	trivy config --exit-code 1 --severity HIGH,CRITICAL --quiet --skip-dirs charts "$$rendered"; \
	trivy config --exit-code 1 --severity HIGH,CRITICAL --quiet --skip-dirs charts .

smoke: ## POST an order and wait until the worker processes it
	bash scripts/smoke.sh $(NAMESPACE) $(RELEASE)-api
