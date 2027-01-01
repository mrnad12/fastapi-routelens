import html
import json
import re
import subprocess
import sys

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient

from fastapi_routelens import export_html, get_dependency_graph, install_dashboard, render_html


def snapshot(document):
    return json.loads(
        re.search(
            r'<script id="graph-data" type="application/json">(.*?)</script>', document, re.DOTALL
        ).group(1)
    )


def test_opt_in_and_no_openapi_or_self_inclusion():
    app = FastAPI(title="Example")
    install_dashboard(app)
    assert TestClient(app).get("/__routelens").status_code == 404
    install_dashboard(app, enabled=True)
    response = TestClient(app).get("/__routelens")
    assert response.status_code == 200
    assert "Example" in response.text and "RouteLens" in response.text
    assert snapshot(response.text) == {"schema_version": 1, "routes": []}
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "/__routelens" not in app.openapi()["paths"]
    assert get_dependency_graph(app) == []


def test_auth_dependency_protects_route():
    app = FastAPI()

    def deny():
        raise HTTPException(401, "No access")

    install_dashboard(app, enabled=True, dependencies=[Depends(deny)])
    assert TestClient(app).get("/__routelens").status_code == 401


def test_enabled_custom_path_and_collision():
    app = FastAPI()

    @app.get("/existing")
    def existing():
        return True

    with pytest.raises(ValueError):
        install_dashboard(app, enabled=True, path="/existing")
    with pytest.raises(ValueError):
        install_dashboard(app, enabled=True, path="/")
    install_dashboard(app, enabled=True, path="/inspect")
    with pytest.raises(ValueError):
        install_dashboard(app, enabled=True, path="/inspect")
    assert TestClient(app).get("/inspect").status_code == 200


def test_html_escapes_untrusted_route_labels_and_title():
    payload = "</script><script>alert(1)</script>"
    app = FastAPI(title=payload)

    @app.get("/hello", name=payload)
    def hello():
        return True

    document = render_html(app)
    assert payload not in document
    assert "&lt;/script&gt;" in document
    assert snapshot(document)["routes"][0]["name"] == payload
    assert "script-src 'nonce-" in html.unescape(document)
    assert "connect-src 'none'" in html.unescape(document)


def test_export_and_live_updates(tmp_path):
    app = FastAPI()
    install_dashboard(app, enabled=True)

    @app.get("/after")
    def after():
        return True

    path = export_html(app, tmp_path / "graph.html")
    assert path.exists()
    assert snapshot(path.read_text())["routes"][0]["path"] == "/after"
    assert snapshot(TestClient(app).get("/__routelens").text)["routes"][0]["path"] == "/after"


def test_cli(tmp_path):
    module = tmp_path / "tmp_example.py"
    module.write_text(
        "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/test')\ndef test(): return True\n"
    )
    path = tmp_path / "graph.json"
    subprocess.run(
        [sys.executable, "-m", "fastapi_routelens", "tmp_example:app", "--json", "-o", str(path)],
        cwd=tmp_path,
        check=True,
    )
    assert json.loads(path.read_text())[0]["path"] == "/test"
