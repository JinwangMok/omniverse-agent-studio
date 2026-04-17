.PHONY: preflight login-ngc build up down logs clean install-linux install-windows format test help

COMPOSE_FILE := docker-compose.yml
ENV_FILE     := .env

-include $(ENV_FILE)

help:
	@echo "Omniverse Agent Studio — available targets:"
	@echo "  preflight        Run system preflight checks"
	@echo "  login-ngc        Authenticate with NVIDIA NGC container registry"
	@echo "  build            Build all service images"
	@echo "  up               Start all services (detached)"
	@echo "  down             Stop all services"
	@echo "  logs             Tail logs from all services"
	@echo "  clean            Stop services and remove volumes"
	@echo "  install-linux    Run Linux install script"
	@echo "  install-windows  Print Windows install instructions"
	@echo "  format           Run formatters (ruff, prettier)"
	@echo "  test             Run all test suites"

preflight:
	@bash scripts/preflight-check.sh

login-ngc:
	@bash scripts/login-ngc.sh

build:
	docker compose -f $(COMPOSE_FILE) build

up:
	docker compose -f $(COMPOSE_FILE) up -d

down:
	docker compose -f $(COMPOSE_FILE) down

logs:
	docker compose -f $(COMPOSE_FILE) logs -f

clean:
	docker compose -f $(COMPOSE_FILE) down -v --remove-orphans

install-linux:
	@bash scripts/install-linux.sh

install-windows:
	@echo "On Windows: open PowerShell as Administrator and run:"
	@echo "  Set-ExecutionPolicy RemoteSigned -Scope CurrentUser"
	@echo "  .\\scripts\\install-windows.ps1"

format:
	@command -v ruff >/dev/null 2>&1 && ruff format services/ || true
	@command -v prettier >/dev/null 2>&1 && prettier --write web/ || true

test:
	@echo "Running USD MCP tests..."
	docker compose -f $(COMPOSE_FILE) run --rm usd-mcp python -m pytest tests/ -v
	@echo "Running Blender MCP tests..."
	docker compose -f $(COMPOSE_FILE) run --rm blender-mcp python -m pytest tests/ -v
	@echo "Running Agent tests..."
	docker compose -f $(COMPOSE_FILE) run --rm agent python -m pytest tests/ -v
