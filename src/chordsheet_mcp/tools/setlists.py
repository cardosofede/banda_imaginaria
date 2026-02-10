"""MCP tools for setlist CRUD operations."""

from __future__ import annotations

import yaml

from ..config import SETLISTS_DIR


def list_setlists() -> list[dict]:
    """List all available setlists."""
    results = []
    for path in sorted(SETLISTS_DIR.glob("*.yaml")):
        with open(path) as f:
            data = yaml.safe_load(f) or {}
        results.append({
            "slug": path.stem,
            "title": data.get("title", ""),
            "event": data.get("event", ""),
            "song_count": len(data.get("songs", [])),
        })
    return results


def read_setlist(slug: str) -> str:
    """Read a setlist's raw YAML content."""
    path = SETLISTS_DIR / f"{slug}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Setlist not found: {slug}")
    return path.read_text(encoding="utf-8")


def save_setlist(slug: str, content: str) -> str:
    """Create or update a setlist YAML file."""
    path = SETLISTS_DIR / f"{slug}.yaml"
    # Validate YAML
    yaml.safe_load(content)
    path.write_text(content, encoding="utf-8")
    return f"Saved: {path.name}"
