# PGteria — Deployment & Infrastructure Guide

## 1. Local Development (Docker Compose)
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

## 2. Production Topology
- **Reverse Proxy / TLS**: Nginx / Cloudflare with TLS 1.3 and strict HSTS headers.
- **Frontend Container**: Next.js standalone build running as non-root `nextjs` user on port `3000`.
- **Backend Container**: Gunicorn with `UvicornWorker` processes running as non-root `appuser` on port `8000`.
- **Database**: Managed PostgreSQL 16 with automated daily snapshots, point-in-time recovery (PITR), and PgBouncer connection pooling.
- **Object Storage**: Private S3-compatible bucket with server-side encryption (`SSE-S3` / `SSE-KMS`) for tenant KYC documents.
