# RouteLens

**See the dependency graph behind your FastAPI application.**

RouteLens is an independent Python package that inspects the declared dependency
tree of your API and produces an interactive, self-contained dashboard. Explore
routes and nested dependencies, discover callables shared across endpoints, and
inspect declared cache and scope settings without running endpoint bodies or
inspected dependencies.

![RouteLens dashboard](https://raw.githubusercontent.com/mrnad12/fastapi-routelens/main/docs/dashboard.png)

## Installation

Install from PyPI once the 0.1.0 release is published:

```sh
pip install fastapi-routelens
```

Or install directly from GitHub:

```sh
pip install git+https://github.com/mrnad12/fastapi-routelens.git
```

The package requires Python 3.10+ and FastAPI 0.115+. RouteLens is a preview
release (0.1.0).

For local development, clone this repository and run `pip install -e '.[dev]'`.

## Quick start

### Safest option: generate a standalone report

```python
from fastapi import FastAPI, Depends
from fastapi_routelens import export_html

app = FastAPI(title="My API")

def get_db():
    return "database"

@app.get("/items")
def items(db: str = Depends(get_db)):
    return []

export_html(app, "dependencies.html")
```

Open the HTML in a browser. It is self-contained, including all CSS and JavaScript,
and needs no internet or server. Export after declaring and including your routes.

### In-app development dashboard

```python
from fastapi_routelens import install_dashboard

install_dashboard(app, enabled=True)
```

Open `/__routelens` in your running development app. No routes are registered
unless explicitly enabled. The dashboard is excluded from OpenAPI and is not
included in its own report.

**Do not expose the dashboard on public/production services.** It reveals your
route paths and callable names. A local report is preferable. If you mount it on
a private service, protect access using your existing authentication:

```python
install_dashboard(
    app,
    enabled=settings.debug,
    path="/internal/dependencies",
    dependencies=[Depends(require_developer)],
)
```

The dashboard respects normal FastAPI route ordering and dependencies (including
application-wide dependencies). It does not bypass authentication. Mount it
before any catch-all route that would shadow its path.

### Programmatic use

```python
from fastapi_routelens import get_dependency_graph, render_html
snapshot = get_dependency_graph(app)
html = render_html(app)
```

Every occurrence retains its callable identity, qualified name and module,
parameter, declared cache flag, scope (if exposed by FastAPI), execution category,
and child dependencies. IDs are snapshot-local and distinguish same-named but
different callable objects. The JSON API intentionally returns a list of routes.
The UI JSON download wraps that list with a `schema_version` field.

### CLI

```sh
routelens myapp.main:app -o dependencies.html
routelens myapp.main:app --json -o dependencies.json
routelens myapp.main:create_app --factory -o dependencies.html
```

Run from the application's importable environment; as with any Python module
import, import-time side effects may occur. The CLI does not start an ASGI
server or invoke application lifespan handlers.

## Dashboard features

- Search routes and dependency names, including nested dependencies.
- Filter by HTTP method or WebSocket.
- Interactive tree with zoom, fit and scroll; click nodes for details.
- Shared-callable index and links to every route using a selected callable.
- Per-occurrence declared cache and scope, execution type, and dependency counts.
- Dark/light mode, responsive layout, and JSON export.
- No network calls, analytics, CDN, or additional runtime dependencies beyond
  FastAPI.

## Limitations

RouteLens is **static introspection**, not profiling or request-time tracing.
It does not execute inspected dependencies, apply runtime
`app.dependency_overrides`, model actual cache keys, resolve mounted sub-apps
(inspect those separately), or capture timings, request data, bound values,
secrets, or returned values. FastAPI application-wide or explicitly supplied
authentication dependencies do execute normally when accessing the mounted UI.

Included routers follow the effective route representation available in your
FastAPI version. Older versions flatten routes when included, so routes added
after an inclusion may not appear, reflecting FastAPI behavior.
Very deep/wide graphs can require zooming and scrolling. Only declared
`Depends`/security dependency trees are represented, not arbitrary calls made
inside endpoint code.

## Development

```sh
pip install -e '.[dev]'
pytest -q
ruff check src tests examples
python -m build
uvicorn examples.demo:app --reload
```

The demo uses a fictional Atlas Data API (no real database or credentials).
Optional browser checks are in `tests/test_ui.py`; install Playwright and a
Chromium browser, then run tests with `ROUTELENS_BROWSER_TESTS=1`.

## License and attribution

MIT; copyright Nadav Avisar.
RouteLens is not affiliated with, endorsed by, or a component of FastAPI.
It was developed with AI assistance using OpenAI ChatGPT and is maintained by Nadav Avisar.
