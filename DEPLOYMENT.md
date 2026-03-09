# Vibra360 — Deployment Guide

## Table of Contents
1. [System Requirements](#1-system-requirements)
2. [Architecture Overview](#2-architecture-overview)
3. [Docker Image Reference](#3-docker-image-reference)
4. [Port Reference](#4-port-reference)
5. [Environment Variables](#5-environment-variables)
6. [Development Deployment](#6-development-deployment)
7. [Production Deployment (Docker Compose)](#7-production-deployment-docker-compose)
8. [SSL Certificates](#8-ssl-certificates)
9. [Database Migrations](#9-database-migrations)
10. [First-Time Setup Checklist](#10-first-time-setup-checklist)
11. [Health Checks & Monitoring](#11-health-checks--monitoring)
12. [Kubernetes Deployment (Helm-style)](#12-kubernetes-deployment-helm-style)
13. [Backup & Recovery](#13-backup--recovery)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. System Requirements

### Minimum (Development / Small Team)
| Resource | Minimum |
|---|---|
| CPU | 4 cores |
| RAM | 8 GB |
| Disk | 50 GB SSD |
| OS | Ubuntu 22.04 LTS / macOS 13+ |
| Docker | 24.x + Docker Compose v2 |

### Recommended (Production)
| Resource | Recommended |
|---|---|
| CPU | 8+ cores |
| RAM | 16 GB |
| Disk | 200 GB SSD (NVMe preferred) |
| OS | Ubuntu 22.04 LTS |
| Docker | 24.x + Docker Compose v2 |

> **AI workload note:** The sentence-transformers embedding model (`all-MiniLM-L6-v2`) is loaded into the backend container at first use. It requires ~500 MB RAM and benefits from multiple CPU cores.

---

## 2. Architecture Overview

```
                         INTERNET
                             │
                    ┌────────▼────────┐
                    │   Nginx (SSL)   │  ports 80, 443
                    │  nginx:1.27-    │
                    │  alpine         │
                    └────┬────────┬───┘
                         │        │
              ┌──────────▼──┐  ┌──▼──────────┐
              │  Frontend   │  │   Backend   │
              │ (Nginx SPA) │  │  (FastAPI)  │
              │ port 80     │  │  port 8000  │
              └─────────────┘  └──────┬──────┘
                                      │
              ┌──────────────┬─────────┴──┬──────────────┐
              │              │            │              │
        ┌─────▼─────┐ ┌──────▼───┐ ┌──────▼───┐ ┌──────▼───┐
        │ PostgreSQL │ │  Redis   │ │  MinIO   │ │  Celery  │
        │ +TimescaleDB│ │ 7-alpine│ │  (S3)    │ │  Worker  │
        │ port 5432  │ │ port 6379│ │ port 9000│ │          │
        └────────────┘ └──────────┘ └──────────┘ └──────────┘
```

**Networks (production):**
- `frontend-net` — nginx ↔ frontend
- `backend-net` — nginx ↔ backend
- `data-net` (internal, no external access) — backend ↔ postgres, redis, minio, worker

---

## 3. Docker Image Reference

### Development Images (auto-built by `docker compose up --build`)

| Service | Base Image | Approx. Size |
|---|---|---|
| `backend` | `python:3.12-slim` | ~2.6 GB (includes ML models) |
| `worker` | `python:3.12-slim` | ~2.6 GB (same image as backend) |
| `frontend` | `node:20-alpine` | ~1.2 GB (includes node_modules) |
| `postgres` | `timescale/timescaledb:latest-pg16` | ~1.5 GB |
| `redis` | `redis:7-alpine` | ~62 MB |
| `minio` | `minio/minio` | ~228 MB |

### Production Images (multi-stage, smaller)

| Service | Base Image | Approx. Size |
|---|---|---|
| `backend` (prod) | `python:3.12-slim` (runtime only) | ~1.2 GB |
| `frontend` (prod) | `nginx:1.27-alpine` (static assets) | ~50 MB |
| `nginx` | `nginx:1.27-alpine` | ~25 MB |

> The backend is large due to `sentence-transformers`, `torch`, and scientific Python packages (numpy, scipy, pandas). This is expected.

---

## 4. Port Reference

### Development (docker-compose.yml)

| Service | Container Port | Host Port | Description |
|---|---|---|---|
| frontend | 3000 | **3000** | Vite dev server |
| backend | 8000 | **8001** | FastAPI (8000 is taken on host) |
| postgres | 5432 | **5433** | PostgreSQL (5432 is taken on host) |
| redis | 6379 | **6379** | Redis |
| minio | 9000 | **9000** | MinIO S3 API |
| minio | 9001 | **9001** | MinIO web console |

### Production (docker-compose.prod.yml)

| Service | Container Port | Host Port | Description |
|---|---|---|---|
| nginx | 80 | **80** | HTTP (redirects to HTTPS) |
| nginx | 443 | **443** | HTTPS (SSL termination) |
| backend | 8000 | (internal) | FastAPI, not exposed publicly |
| postgres | 5432 | (internal) | Only reachable from data-net |
| redis | 6379 | (internal) | Only reachable from data-net |
| minio | 9000 | (internal) | Only reachable from data-net |

---

## 5. Environment Variables

### Development — `.env`

Copy `.env.example` to `.env` and fill in:

```env
# App
JWT_SECRET=your-random-32-char-secret-key
ENVIRONMENT=development
ALLOWED_ORIGINS=http://localhost:3000

# Google Gemini (AI Agent)
GOOGLE_API_KEY=your-google-api-key
GEMINI_MODEL=gemini-1.5-flash

# Email (optional — OTPs print to logs in dev if not set)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your@gmail.com
SMTP_PASSWORD=your-gmail-app-password
EMAILS_FROM=noreply@vibra360.com

# Rate limiting
RATE_LIMIT_ENABLED=false
```

> Note: DB, Redis, and MinIO credentials are hardcoded in docker-compose.yml for dev (`opex360/opex360pass`, `minioadmin`/`minioadmin`).

---

### Production — `.env.prod`

```env
# App
JWT_SECRET=<64-char cryptographically random string>
ENVIRONMENT=production
ALLOWED_ORIGINS=https://yourdomain.com

# Database
DB_NAME=vibra360
DB_USER=vibra360
DB_PASS=<strong-random-password>

# Redis
REDIS_PASSWORD=<strong-random-password>

# MinIO
MINIO_ACCESS_KEY=<random-20-char>
MINIO_JWT_SECRET=<random-40-char>
MINIO_EXTERNAL_HOST=yourdomain.com:9000  # or your CDN endpoint

# Google Gemini
GOOGLE_API_KEY=<your-google-api-key>
GEMINI_MODEL=gemini-1.5-flash

# Email
SMTP_HOST=smtp.yourprovider.com
SMTP_PORT=587
SMTP_USER=noreply@yourdomain.com
SMTP_PASSWORD=<smtp-password>
EMAILS_FROM=noreply@yourdomain.com

# Rate limiting
RATE_LIMIT_ENABLED=true
```

Generate a strong secret key:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## 6. Development Deployment

```bash
# 1. Clone the repo
git clone https://github.com/your-org/Vibra360AI.git
cd Vibra360AI

# 2. Create .env file
cp .env.example .env
# Edit .env with your values (at minimum GOOGLE_API_KEY)

# 3. Start all services
make up
# or: docker compose up -d

# 4. Check status
make ps
# or: docker compose ps

# 5. Run database migrations
make migrate
# or: docker compose exec backend alembic upgrade head

# 6. View logs
make logs              # all services
make logs-backend      # backend only
make logs-frontend     # frontend only

# 7. Access the app
open http://localhost:3000
# API docs: http://localhost:8001/docs
# MinIO console: http://localhost:9001
```

---

## 7. Production Deployment (Docker Compose)

### Step 1: Prepare the server

```bash
# Install Docker Engine + Compose plugin on Ubuntu 22.04
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
newgrp docker

# Verify
docker --version
docker compose version
```

### Step 2: Clone and configure

```bash
git clone https://github.com/your-org/Vibra360AI.git
cd Vibra360AI

# Create production env file
cp .env.prod.example .env.prod
nano .env.prod   # fill in all values
```

### Step 3: Set up SSL certificates

**Option A — Let's Encrypt (recommended for production):**
```bash
sudo apt install certbot
sudo certbot certonly --standalone -d yourdomain.com

# Copy certificates to the expected location
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem infra/nginx/ssl/fullchain.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem infra/nginx/ssl/privkey.pem
sudo chown $USER:$USER infra/nginx/ssl/*.pem
```

**Option B — Self-signed (for testing only):**
```bash
make ssl-gen
# Generates infra/nginx/ssl/fullchain.pem and privkey.pem
```

### Step 4: Build and start production stack

```bash
# Build production images
make prod-build
# or: docker compose -f docker-compose.prod.yml build

# Start all services
make prod-up
# or: docker compose -f docker-compose.prod.yml up -d

# Run migrations
make prod-migrate
# or: docker compose -f docker-compose.prod.yml exec backend alembic upgrade head

# Check status
make prod-ps
# or: docker compose -f docker-compose.prod.yml ps
```

### Step 5: Verify deployment

```bash
# Health check
curl https://yourdomain.com/health
# Expected: {"status":"ok","version":"1.0.0","environment":"production"}

# View logs
make prod-logs
```

---

## 8. SSL Certificates

### Let's Encrypt Auto-Renewal

Add a cron job to renew certificates automatically:

```bash
sudo crontab -e

# Add this line (runs at 2am on the 1st and 15th of each month):
0 2 1,15 * * certbot renew --quiet && \
  cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem /path/to/Vibra360AI/infra/nginx/ssl/fullchain.pem && \
  cp /etc/letsencrypt/live/yourdomain.com/privkey.pem /path/to/Vibra360AI/infra/nginx/ssl/privkey.pem && \
  docker compose -f /path/to/Vibra360AI/docker-compose.prod.yml restart nginx
```

> `.gitignore` excludes `infra/nginx/ssl/*.pem` — SSL certs are never committed to git.

---

## 9. Database Migrations

```bash
# Development
make migrate                          # apply all pending migrations
make migrate-create msg="add column"  # create a new migration

# Production
make prod-migrate                     # apply on the production DB

# Direct DB shell
make db-shell          # development
make prod-db-shell     # production
```

### Database connection details (dev)
```
Host: localhost
Port: 5433
Database: opex360
User: opex360
Password: opex360pass
```

---

## 10. First-Time Setup Checklist

- [ ] `.env` (dev) or `.env.prod` (prod) created with all required values
- [ ] `GOOGLE_API_KEY` set (required for AI Agent)
- [ ] SSL certificates placed in `infra/nginx/ssl/` (production)
- [ ] `docker compose up -d` (or `make prod-up`) runs without errors
- [ ] `make migrate` (or `make prod-migrate`) exits 0
- [ ] `curl http://localhost:8001/health` returns `{"status":"ok"}`
- [ ] Can log in at `http://localhost:3000` with test user: `test@test.com / Test@1234`
- [ ] Upload a CSV in Data Management → equipment auto-discovered
- [ ] Run an analysis → results appear on Analysis page
- [ ] AI Agent answers a question (requires `GOOGLE_API_KEY`)

---

## 11. Health Checks & Monitoring

### Built-in health endpoint
```
GET /health
→ {"status": "ok", "version": "1.0.0", "environment": "production"}
```

### Container health
```bash
docker compose ps              # shows health status for each container
docker inspect <container_id>  # detailed health check history
```

### Recommended uptime monitoring
- **UptimeRobot** or **Better Uptime** — monitor `https://yourdomain.com/health` every 60s
- Set alert thresholds: 1 consecutive failure = alert

### Log aggregation (optional)
The stack logs to stdout/stderr which can be piped to any log aggregator:
```bash
# Loki + Grafana (recommended)
docker plugin install grafana/loki-docker-driver:latest --alias loki --grant-all-permissions

# Then add to docker-compose.prod.yml services:
# logging:
#   driver: loki
#   options:
#     loki-url: "http://localhost:3100/loki/api/v1/push"
```

---

## 12. Kubernetes Deployment (Helm-style)

> The following is a reference architecture for Kubernetes. Exact manifests will depend on your cluster configuration.

### Cluster requirements
- Kubernetes 1.28+
- `cert-manager` (for TLS)
- `ingress-nginx` controller
- A PostgreSQL operator (e.g., CloudNativePG) **or** use a managed DB (RDS, Cloud SQL)
- Persistent Volume provisioner for MinIO and PostgreSQL

### Namespace setup
```bash
kubectl create namespace vibra360
kubectl create secret generic vibra360-secrets \
  --from-env-file=.env.prod \
  -n vibra360
```

### Deployment manifest (backend)
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vibra360-backend
  namespace: vibra360
spec:
  replicas: 2
  selector:
    matchLabels:
      app: vibra360-backend
  template:
    metadata:
      labels:
        app: vibra360-backend
    spec:
      containers:
        - name: backend
          image: your-registry/vibra360-backend:latest
          ports:
            - containerPort: 8000
          envFrom:
            - secretRef:
                name: vibra360-secrets
          resources:
            requests:
              memory: "2Gi"
              cpu: "500m"
            limits:
              memory: "4Gi"
              cpu: "2"
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 5
```

### Service + Ingress
```yaml
apiVersion: v1
kind: Service
metadata:
  name: vibra360-backend
  namespace: vibra360
spec:
  selector:
    app: vibra360-backend
  ports:
    - port: 8000
      targetPort: 8000
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: vibra360-ingress
  namespace: vibra360
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/proxy-body-size: "700m"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - yourdomain.com
      secretName: vibra360-tls
  rules:
    - host: yourdomain.com
      http:
        paths:
          - path: /api/
            pathType: Prefix
            backend:
              service:
                name: vibra360-backend
                port:
                  number: 8000
          - path: /
            pathType: Prefix
            backend:
              service:
                name: vibra360-frontend
                port:
                  number: 80
```

### Resource summary for Kubernetes
| Component | Requests | Limits | Replicas |
|---|---|---|---|
| backend | 2 GB RAM, 0.5 CPU | 4 GB RAM, 2 CPU | 2 |
| worker | 1 GB RAM, 0.5 CPU | 2 GB RAM, 1 CPU | 1 |
| frontend | 64 MB RAM, 0.1 CPU | 128 MB RAM, 0.5 CPU | 2 |
| nginx | 64 MB RAM, 0.1 CPU | 256 MB RAM, 0.5 CPU | 1 |

> Use managed services for PostgreSQL, Redis, and object storage in production Kubernetes (e.g., AWS RDS + ElastiCache + S3).

---

## 13. Backup & Recovery

### PostgreSQL backup
```bash
# Create a dump (runs inside the container)
docker compose exec postgres pg_dump -U opex360 opex360 | gzip > backup_$(date +%Y%m%d).sql.gz

# Restore
gunzip -c backup_20250101.sql.gz | docker compose exec -T postgres psql -U opex360 -d opex360
```

### MinIO backup
```bash
# Install MinIO client
curl -O https://dl.min.io/client/mc/release/linux-amd64/mc
chmod +x mc
./mc alias set vibra http://localhost:9000 minioadmin minioadmin

# Mirror to local folder
./mc mirror vibra/vibra360-reports ./backup-reports/
```

### Automated daily backup (cron)
```bash
# Add to crontab (runs at 3am daily)
0 3 * * * cd /path/to/Vibra360AI && \
  docker compose exec -T postgres pg_dump -U opex360 opex360 | \
  gzip > /backups/pg_$(date +\%Y\%m\%d).sql.gz && \
  find /backups -name "pg_*.sql.gz" -mtime +30 -delete
```

---

## 14. Troubleshooting

### Backend won't start
```bash
docker compose logs backend | tail -50
# Common causes:
# - Database not ready → wait for "healthy" in `make ps`
# - Missing env var → check .env file
# - Port 8001 already in use → lsof -i :8001
```

### AI Agent not responding (503 error)
```bash
# Check GOOGLE_API_KEY is set
docker compose exec backend env | grep GOOGLE_API_KEY

# Check embedding model loaded (first request is slow ~30s)
docker compose logs backend | grep "Embedding model loaded"
```

### CSV upload fails
```bash
# Check backend logs for detail
docker compose logs backend | grep "ERROR\|ingestion"

# Check MinIO is running
curl http://localhost:9000/minio/health/live
```

### Database migration fails
```bash
# Check current migration state
docker compose exec backend alembic current

# View migration history
docker compose exec backend alembic history

# Force to a specific revision (use with caution)
docker compose exec backend alembic stamp head
```

### TypeScript build errors (CI/CD)
```bash
docker compose exec frontend npx tsc --noEmit
# Fix all TS6133 (unused import) errors before deploying
```

### Reset everything (⚠ destructive)
```bash
make down-clean
# This removes ALL volumes (database, MinIO data, Redis cache)
# Only use in development — all data will be lost
```

---

## Quick Reference Card

```bash
# Development
make up              # start
make down            # stop
make logs            # all logs
make logs-backend    # backend logs
make migrate         # run migrations
make db-shell        # PostgreSQL shell
make typecheck       # TypeScript check

# Production
make prod-up         # start production
make prod-down       # stop production
make prod-logs       # production logs
make prod-migrate    # run migrations (prod)
make ssl-gen         # generate self-signed SSL (testing only)

# URLs (development)
# App:         http://localhost:3000
# API:         http://localhost:8001
# API docs:    http://localhost:8001/docs
# MinIO:       http://localhost:9001
# DB:          localhost:5433 (opex360/opex360pass/opex360)
```
