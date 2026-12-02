"""Ollama Cloud Usage — Hermes Desktop + Dashboard plugin.

The backend lives in ``dashboard/plugin_api.py`` and is mounted by the Hermes
web server at ``/api/plugins/ollama-cloud-usage/`` once enabled. The native
Desktop UI lives in ``desktop/plugin.js``.
"""

from __future__ import annotations

import sys


def register(ctx) -> None:  # noqa: ARG001 — UI/API plugin, no agent tools or hooks
    sys.modules.pop("hermes_dashboard_plugin_ollama_cloud_usage_client", None)
    return None
