# YDM HRMS — Production Deployment, Backup & Disaster Recovery Guide

## 1. Production Stack Overview
`docker-compose.yml` orchestrates 7 production containers:
- `postgres` (PostgreSQL 16, `TZ=Asia/Kolkata`)
- `redis` (Redis 7 with AOF persistence)
- `minio` (S3-compatible object storage for documents, resumes & PDF payslips)
- `backend` (FastAPI + Gunicorn/Uvicorn 4 workers + automatic `alembic upgrade head`)
- `worker` (Scheduled background workflow engine)
- `frontend` (Next.js 15 standalone server)
- `nginx` (Reverse proxy with security headers, rate limiting, and SSE buffering disabled)

## 2. Deployment Steps
1. Copy `.env.example` to `.env` and replace `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, and S3 credentials with high-entropy secrets.
2. Set `COOKIE_SECURE=true` and `ENVIRONMENT=production` behind TLS (ALB / Cloudflare / Certbot).
3. Launch services:
   ```bash
   docker compose up -d --build
   ```
4. Seed initial platform data (optional for first bootstrap):
   ```bash
   docker compose exec backend python -m app.seed
   ```
5. Verify health checks:
   - `GET /health` -> `{"status": "healthy"}`
   - `GET /ready` -> `{"status": "ready", "database": "connected"}`
   - OpenAPI Docs -> `/docs`

## 3. Encrypted Backup & Recovery (DR Plan)
- **Automated Daily Backup (cron `0 2 * * *`):**
  ```bash
  BACKUP_ENC_PASSPHRASE="..." ./infra/scripts/backup.sh
  ```
- **Disaster Recovery / Restore:**
  ```bash
  BACKUP_ENC_PASSPHRASE="..." ./infra/scripts/restore.sh /var/backups/ydm-hrms/ydm_hrms_YYYYMMDD_HHMMSS.sql.gz.enc
  ```
- **Rollback Procedure:**
  - Roll back database schema: `docker compose exec backend alembic downgrade -1`
  - Pin previous container tag and run `docker compose up -d`.
