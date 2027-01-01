"""Render self-contained reports or explicitly install a development dashboard."""

import html
import json
import secrets
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from fastapi import APIRouter, FastAPI, params
from fastapi.responses import HTMLResponse

from .graph import _routes, get_dependency_graph

ASSETS = files("fastapi_routelens").joinpath("assets")


def _json_for_html(value: object) -> str:
    # Inert script elements still terminate at </script>; escape HTML delimiters.
    return (
        json.dumps(value, ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _render(app: FastAPI | APIRouter, title: str | None = None) -> tuple[str, str]:
    graph = get_dependency_graph(app)
    nonce = secrets.token_urlsafe(24)
    policy = (
        "default-src 'none'; base-uri 'none'; form-action 'none'; "
        f"script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; img-src data:; "
        "connect-src 'none'; object-src 'none'"
    )
    document = ASSETS.joinpath("dashboard.html").read_text(encoding="utf-8")
    values = {
        "TITLE": html.escape(title or getattr(app, "title", None) or "FastAPI"),
        "CSP": html.escape(policy, quote=True),
        "NONCE": nonce,
        "CSS": ASSETS.joinpath("dashboard.css").read_text(encoding="utf-8"),
        "JS": ASSETS.joinpath("dashboard.js").read_text(encoding="utf-8"),
        "DATA": _json_for_html({"schema_version": 1, "routes": graph}),
    }
    # Single substitution pass so user-controlled labels cannot match placeholders.
    import re

    document = re.sub(
        r"@@(TITLE|CSP|NONCE|CSS|JS|DATA)@@", lambda match: values[match.group(1)], document
    )
    return document, policy


def render_html(app: FastAPI | APIRouter, *, title: str | None = None) -> str:
    """Create an offline interactive HTML report. No endpoints are registered."""
    return _render(app, title)[0]


def export_html(
    app: FastAPI | APIRouter, destination: str | Path, *, title: str | None = None
) -> Path:
    """Write a standalone report to a user-selected path."""
    path = Path(destination)
    path.write_text(render_html(app, title=title), encoding="utf-8")
    return path


def install_dashboard(
    app: FastAPI,
    *,
    enabled: bool = False,
    path: str = "/__routelens",
    dependencies: Sequence[params.Depends] | None = None,
    title: str | None = None,
) -> None:
    """Mount a development-only HTML dashboard when explicitly enabled.

    No routes are added by default. Pass authentication dependencies if needed.
    The dashboard exposes route and callable names: do not expose it publicly.
    It is not included in OpenAPI, and responses are not cached.
    """
    if not enabled:
        return
    if not path.startswith("/") or path == "/" or any(c in path for c in "{}?#"):
        raise ValueError("Dashboard path must be a non-root, literal absolute path")
    for route, context in _routes(app.routes):
        if getattr(context, "path", None) == path:
            raise ValueError(f"A route already exists at {path}")

    def read_dashboard() -> HTMLResponse:
        document, policy = _render(app, title)
        return HTMLResponse(
            document,
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": policy + "; frame-ancestors 'none'",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
            },
        )

    read_dashboard._routelens_dashboard = True
    app.add_api_route(
        path,
        read_dashboard,
        methods=["GET"],
        dependencies=list(dependencies or ()),
        include_in_schema=False,
        name="routelens_dashboard",
    )
