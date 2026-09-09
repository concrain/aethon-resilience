"""Lua script loader -- reads .lua files from the package via importlib.resources."""

from __future__ import annotations

import importlib.resources


def load_script(name: str) -> str:
    """Load a Lua script by name from the lua/ subdirectory."""
    ref = importlib.resources.files("aethon_resilience") / "lua" / f"{name}.lua"
    return ref.read_text(encoding="utf-8")
