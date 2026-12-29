"""Opt-in observability. Run before importing LangChain or LangGraph."""

import os
from pathlib import Path


def configure():
    keyfile = os.getenv("VISITOPS_KEY_FILE")
    if keyfile:
        key = Path(keyfile).read_text().strip()
        os.environ.setdefault("LANGSMITH_API_KEY", key)
    if not os.getenv("LANGSMITH_API_KEY"):
        return False
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_ENDPOINT", "https://aws.api.smith.langchain.com")
    if not os.getenv("LANGSMITH_PROJECT"):
        os.environ.setdefault("LANGSMITH_AGENT_ID", "shramii-visitops")
        os.environ.setdefault("LANGSMITH_AGENT_ENVIRONMENT", "local")
    return os.environ["LANGSMITH_TRACING"].lower() == "true"
