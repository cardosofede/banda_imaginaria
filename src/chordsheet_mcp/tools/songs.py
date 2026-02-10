"""MCP tools for song CRUD operations."""

from __future__ import annotations

from ..config import SONGS_DIR
from ..parser import parse_song


def list_songs() -> list[dict]:
    """List all songs with title, artist, and slug."""
    results = []
    for path in sorted(SONGS_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        song = parse_song(text)
        results.append({
            "slug": path.stem,
            "title": song.title,
            "artist": song.artist,
            "key": song.key,
        })
    return results


def read_song(slug: str) -> str:
    """Read a song's raw text content."""
    path = SONGS_DIR / f"{slug}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Song not found: {slug}")
    return path.read_text(encoding="utf-8")


def save_song(slug: str, content: str) -> str:
    """Create or update a song text file."""
    path = SONGS_DIR / f"{slug}.txt"
    path.write_text(content, encoding="utf-8")
    return f"Saved: {path.name}"


def delete_song(slug: str) -> str:
    """Delete a song file."""
    path = SONGS_DIR / f"{slug}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Song not found: {slug}")
    path.unlink()
    return f"Deleted: {path.name}"
