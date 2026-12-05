"""FastAPI entry point for the local CloudPurge dashboard."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .dashboard import build_dashboard

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_INVENTORY = Path(__file__).resolve().parents[3] / "data" / "sample_inventory.json"


def create_app(inventory_path: Path | None = None) -> FastAPI:
    """Create an application instance; tests can inject a temporary inventory file."""
    selected_inventory = inventory_path or Path(
        os.getenv("CLOUDPURGE_INVENTORY_PATH", str(DEFAULT_INVENTORY))
    )
    app = FastAPI(
        title="CloudPurge",
        version="0.4.0",
        description="Local-only cloud resource governance simulation using synthetic data.",
    )
    app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")

    def dashboard_data() -> dict[str, Any]:
        try:
            return build_dashboard(selected_inventory)
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def dashboard(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={"dashboard": dashboard_data()},
        )

    @app.get("/api/v1/dashboard")
    async def dashboard_api() -> dict[str, Any]:
        return dashboard_data()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "mode": "local-simulation"}

    return app


app = create_app()
