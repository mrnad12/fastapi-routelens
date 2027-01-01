"""Static, read-only inspection of FastAPI's declared dependency trees."""

from collections.abc import Callable, Iterator, Sequence
from functools import partial
from inspect import (
    isasyncgenfunction,
    isbuiltin,
    isclass,
    iscoroutinefunction,
    isfunction,
    isgeneratorfunction,
    ismethod,
)
from typing import Any, Literal, TypedDict

from fastapi import APIRouter, FastAPI, routing
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, APIWebSocketRoute


class DependencyNode(TypedDict):
    callable_id: int | None
    name: str | None
    module: str | None
    parameter: str | None
    use_cache: bool
    scope: str | None
    execution: str
    dependencies: list["DependencyNode"]


class RouteDependencyGraph(TypedDict):
    path: str
    name: str | None
    kind: Literal["http", "websocket"]
    methods: list[str]
    dependencies: list[DependencyNode]


def _label(call: Callable[..., Any]) -> tuple[str, str | None, str]:
    target = call
    while isinstance(target, partial):
        target = target.func
    if isfunction(target) or ismethod(target) or isbuiltin(target) or isclass(target):
        name = target.__qualname__
        module = getattr(target, "__module__", None)
        execution_target = target
    else:
        name, module = type(target).__qualname__, type(target).__module__
        execution_target = type(target).__call__
    if isasyncgenfunction(execution_target):
        execution = "async generator"
    elif isgeneratorfunction(execution_target):
        execution = "generator"
    elif iscoroutinefunction(execution_target):
        execution = "async"
    elif isclass(target):
        execution = "class"
    else:
        execution = "sync"
    return name, module, execution


def _routes(routes: Sequence[Any]) -> Iterator[tuple[Any, Any]]:
    # New FastAPI versions retain lazy router contexts. Older versions flatten
    # included routers into APIRoute/APIWebSocketRoute objects at include time.
    iterator = getattr(routing, "iter_route_contexts", None)
    if iterator is not None:
        for context in iterator(routes):
            yield context.original_route, context
    else:
        for route in routes:
            yield route, route


def get_dependency_graph(app: FastAPI | APIRouter) -> list[RouteDependencyGraph]:
    """Return a JSON-serializable snapshot of HTTP and WebSocket dependencies.

    Each occurrence is kept separately. Callable IDs are local to this snapshot,
    shared by occurrences of the same object, not inferred from function names.
    Dependencies, endpoint bodies and runtime overrides are not executed.
    Mounted sub-applications are intentionally excluded; inspect them separately.
    """
    callable_ids: dict[int, tuple[Callable[..., Any], int]] = {}

    def serialize_node(dependant: Dependant) -> DependencyNode:
        call = dependant.call
        if call is None:
            callable_id, name, module, execution = None, None, None, "unknown"
        else:
            _, callable_id = callable_ids.setdefault(id(call), (call, len(callable_ids)))
            name, module, execution = _label(call)
        return {
            "callable_id": callable_id,
            "name": name,
            "module": module,
            "parameter": dependant.name,
            "use_cache": dependant.use_cache,
            "scope": getattr(dependant, "scope", None),
            "execution": execution,
            "dependencies": [serialize_node(child) for child in dependant.dependencies],
        }

    result: list[RouteDependencyGraph] = []
    for route, context in _routes(app.routes):
        if isinstance(route, APIRoute):
            kind: Literal["http", "websocket"] = "http"
        elif isinstance(route, APIWebSocketRoute):
            kind = "websocket"
        else:
            continue
        # Some releases wrap WebSocket routes in an empty effective context.
        # In those releases the original WebSocket route carries its tree.
        if getattr(context, "dependant", None) is None:
            context = getattr(context, "starlette_route", route) or route
        if getattr(route.endpoint, "_routelens_dashboard", False):
            continue
        result.append(
            {
                "path": context.path,
                "name": context.name,
                "kind": kind,
                "methods": sorted(getattr(context, "methods", None) or ()),
                "dependencies": [serialize_node(child) for child in context.dependant.dependencies],
            }
        )
    return result
