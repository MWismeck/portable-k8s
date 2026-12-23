SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

CLOUD ?= local
CLUSTER_NAME := portable
K3D_CONFIG := infra/local/k3d.yaml
RELEASE := orders
CHART := charts/orders
IMAGE_REGISTRY := ghcr.io/mwismeck/portable-k8s
IMAGE_TAG ?= $(shell git rev-parse --short HEAD)$(shell test -z "$$(git status --porcelain)" || echo -dirty)
APPS := api worker

REVISION ?= main
ARGOCD_CHART_VERSION := 10.20.13
SEALING_KEY_DIR ?= $(HOME)/.config/portable-k8s/sealed-secrets
SEALING_CERT := platform/sealed-secrets/cert.pem
GATEWAY_URL ?= http://localhost:8080
KUBECONFORM_SCHEMAS := -schema-location default \
	-schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json'

.PHONY: help up destroy status sealing-key bootstrap argocd grafana build test lint smoke

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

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

sealing-key: ## Create the Sealed Secrets key pair outside the repo (once per lab)
	@if [ -f "$(SEALING_KEY_DIR)/tls.key" ]; then echo "Key already in $(SEALING_KEY_DIR)"; exit 0; fi; \
	mkdir -p "$(SEALING_KEY_DIR)"; chmod 700 "$(SEALING_KEY_DIR)"; \
	openssl req -x509 -nodes -newkey rsa:4096 -days 3650 -subj "/CN=sealed-secret/O=sealed-secret" \
		-keyout "$(SEALING_KEY_DIR)/tls.key" -out "$(SEALING_KEY_DIR)/tls.crt" 2>/dev/null; \
	chmod 600 "$(SEALING_KEY_DIR)/tls.key"; \
	cp "$(SEALING_KEY_DIR)/tls.crt" $(SEALING_CERT); \
	echo "New key pair: commit $(SEALING_CERT) and reseal every *.sealed.yaml"

bootstrap: ## Install Argo CD and the root app-of-apps (CLOUD=local|gke|eks, REVISION=main)
	@test -d gitops/clusters/$(CLOUD) || { echo "No gitops/clusters/$(CLOUD)"; exit 1; }
	@cmp -s "$(SEALING_KEY_DIR)/tls.crt" $(SEALING_CERT) || \
		{ echo "Sealing key in $(SEALING_KEY_DIR) missing or not matching $(SEALING_CERT)"; exit 1; }
	kubectl -n kube-system create secret tls sealed-secrets-key \
		--cert="$(SEALING_KEY_DIR)/tls.crt" --key="$(SEALING_KEY_DIR)/tls.key" --dry-run=client -o yaml \
		| kubectl label --local -f - -o yaml sealedsecrets.bitnami.com/sealed-secrets-key=active \
		| kubectl apply -f -
	helm upgrade --install argocd argo-cd --repo https://argoproj.github.io/argo-helm \
		--version $(ARGOCD_CHART_VERSION) --namespace argocd --create-namespace \
		-f gitops/bootstrap/argocd-values.yaml --wait --timeout 6m
	sed -e 's|$${CLOUD}|$(CLOUD)|g' -e 's|$${REVISION}|$(REVISION)|g' gitops/bootstrap/root.yaml | kubectl apply -f -
	@echo "Waiting for Argo CD to sync every application..."
	@until kubectl -n argocd get application orders >/dev/null 2>&1; do sleep 5; done
	kubectl -n argocd wait application --all --for=jsonpath='{.status.health.status}'=Healthy --timeout=20m
	kubectl -n argocd get applications

argocd: ## Argo CD UI on http://localhost:8081 (user admin)
	@echo "Password: kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d"
	kubectl -n argocd port-forward svc/argocd-server 8081:80

grafana: ## Grafana on http://localhost:3000 (user admin)
	@echo "Password: kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d"
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80

build: ## Build the app images tagged with the short commit SHA
	@for app in $(APPS); do \
		docker build -t $(IMAGE_REGISTRY)/$$app:$(IMAGE_TAG) apps/$$app; \
	done

test: ## Run the unit tests of every app
	@for app in $(APPS); do (cd apps/$$app && uv run --frozen pytest -q); done

lint: ## helm lint, kubeconform and trivy config
	helm lint $(CHART) -f $(CHART)/values-$(CLOUD).yaml
	@rendered=$$(mktemp -d); trap 'rm -rf "$$rendered"' EXIT; \
	helm template $(RELEASE) $(CHART) -f $(CHART)/values-$(CLOUD).yaml > "$$rendered/orders.yaml"; \
	kubectl kustomize gitops/clusters/$(CLOUD) > "$$rendered/gitops.yaml"; \
	kubectl kustomize platform/config > "$$rendered/platform-config.yaml"; \
	sed -e 's|$${CLOUD}|$(CLOUD)|g' -e 's|$${REVISION}|$(REVISION)|g' gitops/bootstrap/root.yaml > "$$rendered/root.yaml"; \
	kubeconform -strict -summary $(KUBECONFORM_SCHEMAS) "$$rendered"; \
	trivy config --exit-code 1 --severity HIGH,CRITICAL --quiet --skip-dirs charts "$$rendered"; \
	trivy config --exit-code 1 --severity HIGH,CRITICAL --quiet --skip-dirs charts .

smoke: ## POST an order through the Gateway and wait until the worker processes it
	bash scripts/smoke.sh $(GATEWAY_URL)
