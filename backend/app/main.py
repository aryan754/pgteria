"""
PGteria FastAPI Application Entrypoint
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_v1_router

app = FastAPI(
    title="PGteria — Multi-Tenant PG Management SaaS API",
    version="1.0.0",
    description="Production REST API for managing PG properties, hierarchy, admissions, rent ledgers, and operations.",
    docs_url="/api/docs",
    openapi_url="/api/v1/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Organization-ID", "Idempotency-Key"],
)

app.include_router(api_v1_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def healthcheck():
    return {"status": "healthy", "service": "pgteria-api", "version": "1.0.0"}
