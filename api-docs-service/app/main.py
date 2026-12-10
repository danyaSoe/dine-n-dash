from copy import deepcopy
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.openapi.docs import get_swagger_ui_html

app = FastAPI(root_path="/api/docs", docs_url=None, redoc_url=None, openapi_url=None)

SERVICES = (
    ("mobility", "Campus Mobility Service", "http://campus-mobility-service:8000"),
    ("food", "Food Service", "http://food-service:8000"),
    ("meal-planning", "Meal Planning Service", "http://meal-planning-service:8000"),
    ("users", "User Service", "http://user-service:8000"),
)


def _prefix_refs(value: Any, service: str) -> Any:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if key == "$ref" and isinstance(item, str) and item.startswith("#/components/"):
                parts = item.split("/")
                if len(parts) >= 4:
                    parts[3] = f"{service}_{parts[3]}"
                    item = "/".join(parts)
            result[key] = _prefix_refs(item, service)
        return result
    if isinstance(value, list):
        return [_prefix_refs(item, service) for item in value]
    return value


async def build_combined_openapi() -> dict[str, Any]:
    specs: list[tuple[str, str, dict[str, Any]]] = []
    async with httpx.AsyncClient(timeout=8) as client:
        for service, title, base_url in SERVICES:
            try:
                response = await client.get(f"{base_url}/openapi.json")
                response.raise_for_status()
                spec = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise HTTPException(
                    status_code=502,
                    detail=f"OpenAPI schema for {title} is currently unavailable.",
                ) from exc
            specs.append((service, title, spec))

    openapi_version = next(
        (spec.get("openapi") for _, _, spec in specs if spec.get("openapi")),
        "3.1.0",
    )
    combined: dict[str, Any] = {
        "openapi": openapi_version,
        "info": {
            "title": "Dine-N-Dash API",
            "version": "1.0.0",
            "description": (
                "Unified API reference for the Dine-N-Dash gateway. "
                "Paths include their public gateway prefixes."
            ),
        },
        "tags": [{"name": title} for _, title, _ in specs],
        "paths": {},
        "components": {},
    }

    for service, title, spec in specs:
        prefix = f"/api/{service}"
        for path, path_item in spec.get("paths", {}).items():
            public_path = prefix if path == "/" else f"{prefix}{path}"
            path_copy = _prefix_refs(deepcopy(path_item), service)
            for operation in path_copy.values():
                if isinstance(operation, dict) and "responses" in operation:
                    operation["tags"] = [title]
            combined["paths"][public_path] = path_copy

        for category, entries in spec.get("components", {}).items():
            if not isinstance(entries, dict):
                continue
            target = combined["components"].setdefault(category, {})
            for name, value in entries.items():
                target[f"{service}_{name}"] = _prefix_refs(deepcopy(value), service)

    return combined


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "api-docs-service"}


@app.get("/openapi.json", include_in_schema=False)
async def openapi_json() -> dict[str, Any]:
    return await build_combined_openapi()


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def swagger_ui() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/api/docs/openapi.json",
        title="Dine-N-Dash API Docs",
        swagger_ui_parameters={"displayRequestDuration": True},
    )
