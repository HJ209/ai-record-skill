#!/usr/bin/env python3
"""Shared path helpers for the conversation recorder scripts."""

import os
from pathlib import Path


DEFAULT_LOG_DIR = Path(".local") / "conversation-logs"
LOG_DIR_ENV = "CONVERSATION_RECORDER_LOG_DIR"


def resolve_log_dir(project_root: str | Path, log_dir: str | Path | None = None) -> Path:
    """Resolve the configured log directory relative to the project root."""
    root = Path(project_root).expanduser().resolve()
    configured = log_dir or os.environ.get(LOG_DIR_ENV)
    path = Path(configured).expanduser() if configured else DEFAULT_LOG_DIR
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def handbook_path(project_root: str | Path, log_dir: str | Path | None = None) -> Path:
    return resolve_log_dir(project_root, log_dir) / "experience-handbook.md"
