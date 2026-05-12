"""Trace importers.

Importer implementations are intentionally left as plugins after v0.1. The core
TraceSpec already preserves raw payloads so LangGraph, OpenTelemetry,
OpenInference, Langfuse, Phoenix, and LangSmith adapters can be added without
changing the runner contract.
"""

