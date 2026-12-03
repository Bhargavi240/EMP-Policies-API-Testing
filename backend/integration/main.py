"""Minimal FastAPI application entry point for the Integration Gateway."""

from fastapi import FastAPI

from modules.Policies.exceptions import register_policies_exception_handlers
from modules.Policies.main import router as policies_router

app = FastAPI(title="Employee Management Portal API")
register_policies_exception_handlers(app)
app.include_router(policies_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
