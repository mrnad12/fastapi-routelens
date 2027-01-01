import json
from functools import partial
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, WebSocket

from fastapi_routelens import get_dependency_graph


def test_empty_and_no_dependencies():
    app = FastAPI()
    assert get_dependency_graph(app) == []

    @app.get("/hello", include_in_schema=False)
    def hello():
        return "hello"

    routes_before = list(app.routes)
    [route] = get_dependency_graph(app)
    assert route == {
        "path": "/hello",
        "name": "hello",
        "kind": "http",
        "methods": ["GET"],
        "dependencies": [],
    }
    assert app.routes == routes_before


def test_nested_cache_identity_and_no_execution():
    calls = []

    def db():
        calls.append("db")
        return "db"

    async def service(value: Annotated[str, Depends(db)]):
        calls.append("service")
        return value

    app = FastAPI()

    @app.get("/items")
    def items(s: Annotated[str, Depends(service)]):
        return s

    @app.get("/health")
    def health(d: Annotated[str, Depends(db, use_cache=False)]):
        return d

    def override():
        raise AssertionError("Override must not execute")

    app.dependency_overrides[db] = override
    graph = get_dependency_graph(app)
    [nested] = graph[0]["dependencies"]
    [ndb] = nested["dependencies"]
    [direct] = graph[1]["dependencies"]
    assert nested["execution"] == "async"
    assert ndb["callable_id"] == direct["callable_id"]
    assert ndb["parameter"] == "value"
    assert direct["parameter"] == "d"
    assert ndb["use_cache"] and not direct["use_cache"]
    assert json.loads(json.dumps(graph)) == graph
    assert graph == get_dependency_graph(app)
    assert calls == []


def test_same_names_different_identities():
    def factory():
        def dependency():
            return 1

        return dependency

    one, two = factory(), factory()
    app = FastAPI()

    @app.get("/")
    def endpoint(a: Annotated[int, Depends(one)], b: Annotated[int, Depends(two)]):
        return a + b

    [a, b] = get_dependency_graph(app)[0]["dependencies"]
    assert a["name"] == b["name"] and a["callable_id"] != b["callable_id"]


def test_callable_instances_and_partials_do_not_reveal_values():
    class Secret:
        def __init__(self, value):
            self.value = value

        def __repr__(self):
            raise AssertionError("No repr")

        def __call__(self):
            return self.value

    def raw(value: str):
        return value

    a, b = Secret("TOPSECRET-instance"), partial(raw, "TOPSECRET-partial")
    app = FastAPI()

    @app.get("/")
    def route(first: Annotated[str, Depends(a)], second: Annotated[str, Depends(b)]):
        return first, second

    graph = get_dependency_graph(app)
    assert "TOPSECRET" not in json.dumps(graph)
    one, two = graph[0]["dependencies"]
    assert one["name"].endswith("Secret")
    assert two["name"].endswith("raw")


def test_nested_router_effective_paths_and_dependencies():
    def appdep():
        pass

    def parentdep():
        pass

    def childdep():
        pass

    def includeddep():
        pass

    def endpointdep():
        pass

    child = APIRouter(prefix="/child", dependencies=[Depends(childdep)])
    parent = APIRouter(prefix="/parent", dependencies=[Depends(parentdep)])

    @child.get("/items", dependencies=[Depends(endpointdep)])
    def items():
        return []

    parent.include_router(child, dependencies=[Depends(includeddep)])
    app = FastAPI(dependencies=[Depends(appdep)])
    app.include_router(parent, prefix="/a")
    app.include_router(parent, prefix="/b")
    graph = get_dependency_graph(app)
    assert [r["path"] for r in graph] == ["/a/parent/child/items", "/b/parent/child/items"]
    assert graph[0]["dependencies"] == graph[1]["dependencies"]
    assert [d["name"].split(".")[-1] for d in graph[0]["dependencies"]] == [
        "appdep",
        "parentdep",
        "includeddep",
        "childdep",
        "endpointdep",
    ]


def test_websocket_and_http_same_path():
    def token():
        return "t"

    router = APIRouter()

    @router.get("/resource")
    def read(t: Annotated[str, Depends(token)]):
        return t

    @router.websocket("/resource")
    async def stream(ws: WebSocket, t: Annotated[str, Depends(token)]):
        await ws.accept()
        await ws.close()

    app = FastAPI()
    app.include_router(router, prefix="/api")
    http, websocket = get_dependency_graph(app)
    assert http["path"] == websocket["path"] == "/api/resource"
    assert http["kind"] == "http" and http["methods"] == ["GET"]
    assert websocket["kind"] == "websocket" and websocket["methods"] == []
    assert http["dependencies"] == websocket["dependencies"]


def test_mounted_app_separate():
    app = FastAPI()
    sub = FastAPI()

    @sub.get("/resource")
    def resource():
        return 1

    app.mount("/sub", sub)
    assert get_dependency_graph(app) == []
    assert get_dependency_graph(sub)[0]["path"] == "/resource"


def test_generator_async_generator():
    def a():
        yield "a"

    async def b():
        yield "b"

    app = FastAPI()

    @app.get("/")
    def route(first: Annotated[str, Depends(a)], second: Annotated[str, Depends(b)]):
        return first, second

    nodes = get_dependency_graph(app)[0]["dependencies"]
    assert [n["execution"] for n in nodes] == ["generator", "async generator"]
