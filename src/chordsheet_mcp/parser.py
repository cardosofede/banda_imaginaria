"""Parse chord sheet text files into Song dataclasses."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import yaml

# Chord token pattern: root note + optional accidentals + optional quality/extensions
# Matches things like: A, Bb, F#m, C#7, Dm7, G#m7, A7(4), Bm/A, D/F#, A#4, D7M, B2(7), D9, D7(9)
CHORD_TOKEN = re.compile(
    r"^[A-G][#b]?"  # root + accidental
    r"(?:m|min|maj|dim|aug|sus|add)?"  # quality
    r"[0-9]?"  # extension number
    r"(?:\([0-9]+\))?"  # parenthetical extension like (4) or (7)
    r"(?:[Mj]|maj|M7|7M)?"  # major 7 variants like 7M, M
    r"(?:/[A-G][#b]?)?"  # slash bass note
    r"$"
)


def is_chord_token(token: str) -> bool:
    """Check if a single token looks like a chord."""
    return bool(CHORD_TOKEN.match(token))


def is_chord_line(line: str) -> bool:
    """Determine if a line consists only of chord tokens and whitespace."""
    stripped = line.strip()
    if not stripped:
        return False
    tokens = stripped.split()
    if not tokens:
        return False
    chord_count = sum(1 for t in tokens if is_chord_token(t))
    # At least half should be chord tokens and at least one must be
    return chord_count > 0 and chord_count >= len(tokens) * 0.5


@dataclass
class Section:
    name: str
    lines: list[str] = field(default_factory=list)
    section_type: str = "normal"  # normal, progression, tab


@dataclass
class InlineNote:
    """A note block embedded in the song body."""
    text: str


@dataclass
class Song:
    title: str = ""
    artist: str = ""
    key: str = ""
    capo: str = ""
    layout: str = "standard"
    notes: str = ""
    side_by_side: list[list[str]] = field(default_factory=list)
    columns: dict[str, list[str]] = field(default_factory=dict)
    structure: str = ""
    sections: list[Section] = field(default_factory=list)
    raw_metadata: dict = field(default_factory=dict)


def parse_song(text: str) -> Song:
    """Parse a song text file into a Song dataclass."""
    song = Song()
    lines = text.split("\n")

    # Parse YAML frontmatter
    content_start = 0
    if lines and lines[0].strip() == "---":
        end_idx = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end_idx = i
                break
        if end_idx is not None:
            frontmatter = "\n".join(lines[1:end_idx])
            meta = yaml.safe_load(frontmatter) or {}
            song.raw_metadata = meta
            song.title = meta.get("title", "")
            song.artist = meta.get("artist", "")
            song.key = meta.get("key", "")
            song.capo = meta.get("capo", "")
            song.layout = meta.get("layout", "standard")
            song.notes = meta.get("notes", "")
            song.structure = meta.get("structure", "")
            side = meta.get("side_by_side", [])
            if side:
                song.side_by_side = side
            columns = meta.get("columns", {})
            if columns:
                song.columns = columns
            content_start = end_idx + 1

    # Parse sections from body
    body_lines = lines[content_start:]
    current_section: Section | None = None
    in_note_block = False
    note_lines: list[str] = []

    section_header = re.compile(r"^\[(.+)\]\s*$")
    progression_header = re.compile(r"^\[Progression:\s*(.+)\]\s*$")
    tab_header = re.compile(r"^\[Tab:\s*(.+)\]\s*$")

    for line in body_lines:
        # Handle inline note blocks
        if line.strip() == "{note}":
            in_note_block = True
            note_lines = []
            continue
        if line.strip() == "{/note}":
            in_note_block = False
            if current_section:
                current_section.lines.append("{note}" + "\n".join(note_lines) + "{/note}")
            continue
        if in_note_block:
            note_lines.append(line)
            continue

        # Check for section headers
        prog_match = progression_header.match(line.strip())
        tab_match = tab_header.match(line.strip())
        header_match = section_header.match(line.strip())

        if prog_match:
            current_section = Section(name=prog_match.group(1), section_type="progression")
            song.sections.append(current_section)
        elif tab_match:
            current_section = Section(name=tab_match.group(1), section_type="tab")
            song.sections.append(current_section)
        elif header_match:
            current_section = Section(name=header_match.group(1))
            song.sections.append(current_section)
        elif current_section is not None:
            current_section.lines.append(line)
        # Lines before any section header are ignored (usually blank)

    # Strip trailing blank lines from each section
    for section in song.sections:
        while section.lines and not section.lines[-1].strip():
            section.lines.pop()

    return song
