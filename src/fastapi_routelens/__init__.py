"""RouteLens — inspect and explore FastAPI dependencies."""

from .dashboard import export_html, install_dashboard, render_html
from .graph import DependencyNode, RouteDependencyGraph, get_dependency_graph

__all__ = [
    "DependencyNode",
    "RouteDependencyGraph",
    "export_html",
    "get_dependency_graph",
    "install_dashboard",
    "render_html",
]
__version__ = "0.1.0"
