.PHONY: up down build logs ps migrate seed test lint clean \
        prod-up prod-down prod-build prod-logs prod-ps ssl-gen

# ─── Development ───────────────────────────────────────────────────────────

up:
	docker compose up -d

up-build:
	docker compose up -d --build

down:
	docker compose down

down-clean:
	docker compose down -v

build:
	docker compose build

logs:
	docker compose logs -f

logs-backend:
	docker compose logs -f backend

logs-worker:
	docker compose logs -f worker

logs-frontend:
	docker compose logs -f frontend

ps:
	docker compose ps

# ─── Database ──────────────────────────────────────────────────────────────

migrate:
	docker compose exec backend bash -c "PYTHONPATH=/app alembic -c alembic/alembic.ini upgrade head"

migrate-create:
	docker compose exec backend bash -c "PYTHONPATH=/app alembic -c alembic/alembic.ini revision --autogenerate -m \"$(msg)\""

db-shell:
	docker compose exec postgres psql -U opex360 -d opex360

# ─── Backend / Frontend shells ─────────────────────────────────────────────

backend-shell:
	docker compose exec backend bash

frontend-shell:
	docker compose exec frontend sh

# ─── Testing / Linting ────────────────────────────────────────────────────

test:
	docker compose exec backend pytest -v

lint:
	docker compose exec backend ruff check app/

typecheck:
	docker compose exec frontend npx tsc --noEmit

# ─── Cleanup ───────────────────────────────────────────────────────────────

clean:
	docker compose down -v --rmi local
	rm -rf frontend/node_modules frontend/dist
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# ─── Production ────────────────────────────────────────────────────────────

prod-up:
	docker compose -f docker-compose.prod.yml up -d

prod-up-build:
	docker compose -f docker-compose.prod.yml up -d --build

prod-down:
	docker compose -f docker-compose.prod.yml down

prod-build:
	docker compose -f docker-compose.prod.yml build

prod-logs:
	docker compose -f docker-compose.prod.yml logs -f

prod-ps:
	docker compose -f docker-compose.prod.yml ps

prod-db-shell:
	docker compose -f docker-compose.prod.yml exec postgres psql -U $${DB_USER} -d $${DB_NAME}

prod-migrate:
	docker compose -f docker-compose.prod.yml exec backend alembic upgrade head

# ─── SSL Certificate generation (self-signed, for local prod testing) ──────

ssl-gen:
	@echo "Generating self-signed SSL certificates for local testing..."
	@mkdir -p infra/nginx/ssl
	openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
	  -keyout infra/nginx/ssl/privkey.pem \
	  -out infra/nginx/ssl/fullchain.pem \
	  -subj "/C=US/ST=Dev/L=Dev/O=Vibra360/CN=localhost"
	@echo "Certificates generated at infra/nginx/ssl/"
	@echo "NOTE: These are self-signed and for local testing only."
	@echo "      Use Let's Encrypt certbot for production."
