"""Export the graph for an importable local FastAPI application."""

import argparse
import importlib
import json
import sys
from pathlib import Path

from fastapi import APIRouter, FastAPI

from .dashboard import export_html
from .graph import get_dependency_graph


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", help="Import path, e.g. myapp.main:app")
    parser.add_argument("-o", "--output", type=Path, default=Path("routelens.html"))
    parser.add_argument(
        "--json", action="store_true", help="Export structured JSON instead of HTML"
    )
    parser.add_argument(
        "--factory", action="store_true", help="Call an importable zero-argument factory"
    )
    args = parser.parse_args()
    module_name, sep, attribute = args.app.partition(":")
    if not sep or not module_name or not attribute:
        parser.error("Use module:attribute")
    # Console scripts normally start with the bin directory on sys.path.
    # An explicit module:attribute can be resolved from the user's working directory.
    sys.path.insert(0, str(Path.cwd()))
    try:
        app = importlib.import_module(module_name)
        for part in attribute.split("."):
            app = getattr(app, part)
        if args.factory:
            app = app()
    except (ImportError, AttributeError) as exc:
        parser.error(f"Cannot import application: {exc}")
    if not isinstance(app, (FastAPI, APIRouter)):
        parser.error("Target must be a FastAPI app or APIRouter")
    if args.json:
        args.output.write_text(json.dumps(get_dependency_graph(app), indent=2), encoding="utf-8")
    else:
        export_html(app, args.output)
    print(f"Exported {args.output}")
