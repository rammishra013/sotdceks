# Vibra360AI

Vibra360AI is a modern, modular platform for advanced vibration analytics, condition monitoring, and predictive maintenance. It is designed to migrate and enhance the original Dash-based monolith into a scalable, maintainable architecture using React, FastAPI, PostgreSQL, and Docker.

---

## Table of Contents
- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Features](#features)
- [Getting Started](#getting-started)
- [Development Workflow](#development-workflow)
- [Key Commands](#key-commands)
- [Critical Gotchas](#critical-gotchas)
- [Directory Structure](#directory-structure)
- [Test Users](#test-users)
- [Email & Notifications](#email--notifications)
- [Contributing](#contributing)
- [License](#license)

---

## Project Overview
Vibra360AI provides a robust, cloud-ready solution for industrial vibration data analysis, leveraging modern web technologies and best practices. The project is actively migrating from a Dash monolith (see `reference/`) to a microservices-based stack for improved scalability, maintainability, and developer experience.

## Architecture
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS (dark navy theme)
- **Backend:** FastAPI, SQLAlchemy (async), Alembic
- **Database:** PostgreSQL 16, TimescaleDB, pgvector
- **Cache:** Redis 7
- **Storage:** MinIO (S3-compatible)
- **Workers:** Celery (with Redis broker)
- **Containerization:** Docker Compose (multi-service)

## Features
- Modern, responsive UI for vibration analytics
- Secure authentication (JWT, bcrypt)
- Real-time and historical data visualization
- AI/ML integration for fault diagnosis
- Scalable API with async support
- Role-based access control
- Email notifications (SMTP or console fallback)
- Extensible microservices architecture

## Getting Started
### Prerequisites
- Docker & Docker Compose
- Node.js (for local frontend dev)
- Python 3.11+

### Quick Start
```bash
git clone https://github.com/your-org/Vibra360AI.git
cd Vibra360AI
docker compose up -d
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8001
- PostgreSQL: localhost:5433 (user: vibra360)
- MinIO: http://localhost:9000

### Stopping Services
```bash
docker compose down
```

## Development Workflow
- **Frontend:**
  - Located in `frontend/`
  - Uses Vite for fast HMR
  - Tailwind CSS for styling
  - State: Zustand, TanStack Query
  - API: Axios with JWT interceptor
- **Backend:**
  - Located in `backend/app/`
  - FastAPI routers in `api/v1/`
  - Models in `models/`, schemas in `schemas/`, business logic in `services/`
  - Auth in `core/security.py`
  - Alembic for migrations
- **Reference Dash App:**
  - Legacy code in `reference/`
  - Use for migration reference only

## Key Commands
- `docker compose up -d` — Start all services
- `docker compose logs backend` — Backend logs (OTPs print here in dev mode)
- `docker compose restart frontend` — Restart frontend after Vite config changes
- `docker compose exec backend sh` — Shell into backend container
- `docker compose exec postgres psql -U vibra360 -d vibra360` — DB shell

## Critical Gotchas
- **passlib + bcrypt 5.0 = BROKEN:** Use `bcrypt` directly, never import passlib.
- **bcrypt 72-byte limit:** Use `hashlib.sha256` for token hashing, bcrypt only for passwords/OTPs.
- **Vite proxy + Node 20 Docker:** Set `VITE_API_URL=http://localhost:8001` and skip Vite proxy.
- **Vite config changes:** Must restart frontend container.
- **SQLAlchemy `metadata` reserved:** Use `metadata_` in models.
- **TimescaleDB hypertables:** Must use composite PKs (include time column).
- **@types/react-plotly.js:** Use version 2.6.4.
- **Ports:** Use 5433 (Postgres) and 8001 (backend) on host.

## Directory Structure
```
Vibra360AI/
├── backend/         # FastAPI app, models, services, migrations
├── frontend/        # React app, components, hooks, pages
├── reference/       # Legacy Dash app (for migration reference)
├── infra/           # Infrastructure (k8s, nginx, postgres, redis)
├── bin/             # Project plans, scripts, documentation
├── docs/            # Data exports, documentation
├── docker-compose.yml
└── ...
```

## Test Users
- **User:** test@test.com / Password: Test@1234
- **Admin:** admin@vibra360.com (from DB seed)

## Email & Notifications
- SMTP configured in `.env` (Gmail app password recommended)
- If SMTP is not set, OTPs print to backend console


## License
See [reference/license.txt](reference/license.txt)

---
