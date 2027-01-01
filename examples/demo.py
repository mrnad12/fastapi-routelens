"""A realistic data-platform API to demonstrate RouteLens."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, WebSocket

from fastapi_routelens import install_dashboard


async def get_database() -> AsyncIterator[str]:
    yield "database"


def get_settings() -> str:
    return "settings"


async def get_tenant(settings: Annotated[str, Depends(get_settings)]) -> str:
    return "tenant"


async def authenticate(tenant: Annotated[str, Depends(get_tenant)]) -> str:
    return "principal"


async def get_repository(
    db: Annotated[str, Depends(get_database)], tenant: Annotated[str, Depends(get_tenant)]
) -> str:
    return "repository"


async def get_query_service(
    repository: Annotated[str, Depends(get_repository)],
    principal: Annotated[str, Depends(authenticate)],
) -> str:
    return "query"


async def get_ingestion_service(repository: Annotated[str, Depends(get_repository)]) -> str:
    return "ingestion"


async def audit_context(tenant: Annotated[str, Depends(get_tenant, use_cache=False)]) -> str:
    return "audit"


app = FastAPI(title="Atlas Data API")
api = APIRouter(prefix="/v1")


@api.get("/datasets")
async def datasets(
    service: Annotated[str, Depends(get_query_service)],
    audit: Annotated[str, Depends(audit_context)],
):
    return []


@api.get("/datasets/{id}")
async def dataset(
    id: str,
    repository: Annotated[str, Depends(get_repository)],
    user: Annotated[str, Depends(authenticate)],
):
    return {"id": id}


@api.post("/datasets")
async def create_dataset(
    repository: Annotated[str, Depends(get_repository)], user: Annotated[str, Depends(authenticate)]
):
    return {"created": True}


@api.post("/ingestion/jobs")
async def ingestion_job(
    service: Annotated[str, Depends(get_ingestion_service)],
    user: Annotated[str, Depends(authenticate)],
):
    return {"queued": True}


@api.get("/ingestion/jobs/{id}")
async def job(id: str, repository: Annotated[str, Depends(get_repository)]):
    return {"id": id}


@api.delete("/datasets/{id}")
async def delete_dataset(
    id: str,
    user: Annotated[str, Depends(authenticate)],
    repository: Annotated[str, Depends(get_repository)],
):
    return {"deleted": id}


@api.get("/health")
async def health():
    return {"ok": True}


@api.websocket("/events")
async def events(ws: WebSocket, tenant: Annotated[str, Depends(get_tenant)]):
    await ws.accept()
    await ws.close()


app.include_router(api)
install_dashboard(app, enabled=True)
