"""Generate PDF setlists from parsed Song objects using fpdf2."""

from __future__ import annotations

from pathlib import Path

import yaml
from fpdf import FPDF

from .config import SONGS_DIR, SETLISTS_DIR, OUTPUT_DIR
from .parser import Song, Section, parse_song, is_chord_line

# Colors
CHORD_COLOR = (196, 30, 58)  # #c41e3a
BLACK = (34, 34, 34)  # #222
GRAY = (102, 102, 102)  # #666
SECTION_COLOR = (68, 68, 68)  # #444
LIGHT_GRAY = (200, 200, 200)

# Font sizes (standard layout)
TITLE_SIZE = 26
ARTIST_SIZE = 14
KEY_SIZE = 11
SECTION_TITLE_SIZE = 10
BODY_SIZE = 11
NOTE_SIZE = 10
SONG_NUM_SIZE = 12

# Font sizes (compact layout)
COMPACT_TITLE_SIZE = 20
COMPACT_ARTIST_SIZE = 11
COMPACT_KEY_SIZE = 10
COMPACT_SECTION_TITLE_SIZE = 8
COMPACT_BODY_SIZE = 9
COMPACT_NOTE_SIZE = 8

# Page dimensions
PAGE_W = 210  # A4 width mm
PAGE_H = 297  # A4 height mm
MARGIN = 15
CONTENT_W = PAGE_W - 2 * MARGIN


class SetlistPDF(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_auto_page_break(auto=True, margin=MARGIN)
        self.set_margins(MARGIN, MARGIN, MARGIN)

    def _set_font_mono(self, style: str = "", size: float = BODY_SIZE) -> None:
        self.set_font("Courier", style, size)

    def _set_font_sans(self, style: str = "", size: float = BODY_SIZE) -> None:
        self.set_font("Helvetica", style, size)

    def render_cover(self, band_name: str, event: str, songs: list[Song]) -> None:
        self.add_page()
        # Center vertically - put content starting at ~30% down
        self.set_y(PAGE_H * 0.25)

        self._set_font_sans("B", 36)
        self.set_text_color(*BLACK)
        self.cell(CONTENT_W, 15, band_name, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(8)

        self._set_font_sans("B", 24)
        self.set_text_color(*CHORD_COLOR)
        self.cell(CONTENT_W, 12, event, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(15)

        self._set_font_sans("", 14)
        self.set_text_color(*BLACK)
        for i, song in enumerate(songs, 1):
            line = f"{i}. {song.title} - {song.artist}"
            self.cell(CONTENT_W, 10, line, align="L", new_x="LMARGIN", new_y="NEXT")

    def render_song(self, song: Song, number: int, total: int) -> None:
        compact = song.layout == "compact"
        self.add_page()

        title_size = COMPACT_TITLE_SIZE if compact else TITLE_SIZE
        artist_size = COMPACT_ARTIST_SIZE if compact else ARTIST_SIZE
        key_size = COMPACT_KEY_SIZE if compact else KEY_SIZE
        section_size = COMPACT_SECTION_TITLE_SIZE if compact else SECTION_TITLE_SIZE
        body_size = COMPACT_BODY_SIZE if compact else BODY_SIZE
        note_size = COMPACT_NOTE_SIZE if compact else NOTE_SIZE
        line_h = 3.8 if compact else 5.0

        # Song number
        self._set_font_sans("", SONG_NUM_SIZE if not compact else 10)
        self.set_text_color(*GRAY)
        self.cell(CONTENT_W, 5, f"Song {number} of {total}", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

        # Title
        self._set_font_sans("B", title_size)
        self.set_text_color(*BLACK)
        self.cell(CONTENT_W, title_size * 0.45, song.title, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

        # Artist
        self._set_font_sans("I", artist_size)
        self.set_text_color(*GRAY)
        self.cell(CONTENT_W, artist_size * 0.45, song.artist, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

        # Key info
        key_parts = []
        if song.key:
            key_parts.append(f"Key: {song.key}")
        if song.capo:
            key_parts.append(f"Capo: {song.capo}")
        if key_parts:
            self._set_font_sans("B", key_size)
            self.set_text_color(*BLACK)
            self.cell(CONTENT_W, 5, "    ".join(key_parts), align="C", new_x="LMARGIN", new_y="NEXT")

        self.ln(3 if compact else 5)

        # Structure line (if present)
        if song.structure:
            self._set_font_sans("I", 9 if compact else 10)
            self.set_text_color(*GRAY)
            self.cell(CONTENT_W, 4, song.structure, align="C", new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

        # Check if using new column layout
        if song.columns and (song.columns.get("left") or song.columns.get("right")):
            self._render_columns(song, section_size, body_size, line_h, compact)
        else:
            # Use legacy side-by-side rendering
            # Build side-by-side map: section_name -> group_index
            side_by_side_map: dict[str, int] = {}
            for group_idx, group in enumerate(song.side_by_side):
                for name in group:
                    side_by_side_map[name] = group_idx

            # Render sections
            rendered_groups: set[int] = set()
            for section in song.sections:
                group_idx = side_by_side_map.get(section.name)
                if group_idx is not None:
                    if group_idx in rendered_groups:
                        continue  # Already rendered as part of a group
                    rendered_groups.add(group_idx)
                    group_names = song.side_by_side[group_idx]
                    group_sections = [s for s in song.sections if s.name in group_names]
                    self._render_side_by_side(group_sections, section_size, body_size, line_h, compact)
                else:
                    self._render_section(section, section_size, body_size, line_h, compact)

        # Notes at bottom
        if song.notes:
            self.ln(3)
            self._set_font_sans("I", note_size)
            self.set_text_color(*GRAY)
            # Draw a light top border
            y = self.get_y()
            self.set_draw_color(*LIGHT_GRAY)
            self.line(MARGIN, y, MARGIN + CONTENT_W, y)
            self.ln(2)
            self.multi_cell(CONTENT_W, note_size * 0.4, song.notes)

    def _render_section(
        self, section: Section, section_size: float, body_size: float, line_h: float, compact: bool
    ) -> None:
        # Section title
        self._set_font_sans("B", section_size)
        self.set_text_color(*SECTION_COLOR)
        self.cell(CONTENT_W, section_size * 0.5, section.name.upper(), new_x="LMARGIN", new_y="NEXT")
        self.ln(1 if compact else 2)

        if section.section_type == "progression":
            # Single-line chord progression
            self._set_font_mono("B", body_size + 1)
            self.set_text_color(*CHORD_COLOR)
            text = " ".join(section.lines).strip()
            self.cell(CONTENT_W, line_h, text, new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(*BLACK)
            self.ln(2 if compact else 4)
            return

        if section.section_type == "tab":
            self._set_font_mono("", body_size)
            self.set_text_color(*BLACK)
            for line in section.lines:
                self.cell(CONTENT_W, line_h, line, new_x="LMARGIN", new_y="NEXT")
            self.ln(2 if compact else 4)
            return

        # Normal section: chord lines + lyrics
        for line in section.lines:
            # Handle inline note blocks
            if line.startswith("{note}") and line.endswith("{/note}"):
                note_text = line[6:-7]
                self._set_font_sans("I", body_size - 1)
                self.set_text_color(*GRAY)
                self.multi_cell(CONTENT_W, line_h, note_text)
                continue

            if is_chord_line(line):
                self._set_font_mono("B", body_size)
                self.set_text_color(*CHORD_COLOR)
            else:
                self._set_font_mono("", body_size)
                self.set_text_color(*BLACK)
            self.cell(CONTENT_W, line_h, line, new_x="LMARGIN", new_y="NEXT")

        self.ln(2 if compact else 4)

    def _render_side_by_side(
        self, sections: list[Section], section_size: float, body_size: float, line_h: float, compact: bool
    ) -> None:
        """Render 2 sections side by side in columns."""
        if len(sections) < 2:
            for s in sections:
                self._render_section(s, section_size, body_size, line_h, compact)
            return

        col_w = (CONTENT_W - 6) / 2  # 6mm gap for better separation
        start_y = self.get_y()
        col_heights = []

        for col_idx, section in enumerate(sections[:2]):
            x = MARGIN + col_idx * (col_w + 6)
            self.set_xy(x, start_y)
            section_start_y = start_y

            # Section title
            self._set_font_sans("B", section_size)
            self.set_text_color(*SECTION_COLOR)
            self.cell(col_w, section_size * 0.5, section.name.upper(), new_x="LEFT", new_y="NEXT")
            self.set_x(x)
            self.ln(1)

            # Lines
            for line in section.lines:
                self.set_x(x)
                if is_chord_line(line):
                    self._set_font_mono("B", body_size)
                    self.set_text_color(*CHORD_COLOR)
                else:
                    self._set_font_mono("", body_size)
                    self.set_text_color(*BLACK)
                self.cell(col_w, line_h, line, new_x="LEFT", new_y="NEXT")
            
            # Track this column's height
            col_heights.append(self.get_y())

        # Move Y past the tallest column
        max_y = max(col_heights) if col_heights else self.get_y()
        self.set_xy(MARGIN, max_y)
        self.ln(1 if compact else 2)

    def _render_columns(
        self, song: Song, section_size: float, body_size: float, line_h: float, compact: bool
    ) -> None:
        """Render sections in two columns with independent vertical flow."""
        col_w = (CONTENT_W - 6) / 2  # 6mm gap between columns for more text space
        left_sections = song.columns.get("left", [])
        right_sections = song.columns.get("right", [])
        
        # Create section lookup
        section_map = {s.name: s for s in song.sections}
        
        start_y = self.get_y()
        left_y = start_y
        right_y = start_y
        
        # Render left column
        max_left_sections = len(left_sections)
        max_right_sections = len(right_sections)
        max_sections = max(max_left_sections, max_right_sections)
        
        for i in range(max_sections):
            # Render left section if available
            if i < max_left_sections:
                section_name = left_sections[i]
                if section_name in section_map:
                    section = section_map[section_name]
                    self.set_xy(MARGIN, left_y)
                    self._render_single_section_in_column(section, section_size, body_size, line_h, compact, col_w)
                    left_y = self.get_y()
            
            # Render right section if available
            if i < max_right_sections:
                section_name = right_sections[i]
                if section_name in section_map:
                    section = section_map[section_name]
                    self.set_xy(MARGIN + col_w + 6, right_y)
                    self._render_single_section_in_column(section, section_size, body_size, line_h, compact, col_w)
                    right_y = self.get_y()
        
        # Set final Y position past both columns
        final_y = max(left_y, right_y)
        self.set_xy(MARGIN, final_y)
        self.ln(2 if compact else 3)

    def _render_single_section_in_column(
        self, section: Section, section_size: float, body_size: float, line_h: float, compact: bool, col_w: float
    ) -> None:
        """Render a single section within a column."""
        current_x = self.get_x()
        
        # Section title
        self._set_font_sans("B", section_size)
        self.set_text_color(*SECTION_COLOR)
        self.cell(col_w, section_size * 0.5, section.name.upper(), new_x="LEFT", new_y="NEXT")
        self.set_x(current_x)
        self.ln(1 if compact else 2)

        if section.section_type == "progression":
            # Single-line chord progression
            self._set_font_mono("B", body_size + 1)
            self.set_text_color(*CHORD_COLOR)
            text = " ".join(section.lines).strip()
            self.cell(col_w, line_h, text, new_x="LEFT", new_y="NEXT")
            self.set_text_color(*BLACK)
            self.ln(2 if compact else 4)
            return

        if section.section_type == "tab":
            self._set_font_mono("", body_size)
            self.set_text_color(*BLACK)
            for line in section.lines:
                self.set_x(current_x)
                self.cell(col_w, line_h, line, new_x="LEFT", new_y="NEXT")
            self.ln(2 if compact else 4)
            return

        # Normal section: chord lines + lyrics
        for line in section.lines:
            self.set_x(current_x)
            # Handle inline note blocks
            if line.startswith("{note}") and line.endswith("{/note}"):
                note_text = line[6:-7]
                self._set_font_sans("I", body_size - 1)
                self.set_text_color(*GRAY)
                self.multi_cell(col_w, line_h, note_text)
                continue

            if is_chord_line(line):
                self._set_font_mono("B", body_size)
                self.set_text_color(*CHORD_COLOR)
            else:
                self._set_font_mono("", body_size)
                self.set_text_color(*BLACK)
            
            self.cell(col_w, line_h, line, new_x="LEFT", new_y="NEXT")

        self.ln(2 if compact else 3)


def generate_setlist_pdf(setlist_slug: str) -> Path:
    """Generate a PDF for the given setlist and return the output path."""
    setlist_path = SETLISTS_DIR / f"{setlist_slug}.yaml"
    if not setlist_path.exists():
        raise FileNotFoundError(f"Setlist not found: {setlist_slug}")

    with open(setlist_path) as f:
        setlist_data = yaml.safe_load(f)

    band_name = setlist_data.get("title", "Setlist")
    event = setlist_data.get("event", "")
    song_slugs = setlist_data.get("songs", [])

    # Parse all songs
    songs: list[Song] = []
    for slug in song_slugs:
        song_path = SONGS_DIR / f"{slug}.txt"
        if not song_path.exists():
            raise FileNotFoundError(f"Song not found: {slug}")
        text = song_path.read_text(encoding="utf-8")
        songs.append(parse_song(text))

    # Build PDF
    pdf = SetlistPDF()
    pdf.render_cover(band_name, event, songs)
    for i, song in enumerate(songs, 1):
        pdf.render_song(song, i, len(songs))

    output_path = OUTPUT_DIR / f"{setlist_slug}.pdf"
    pdf.output(str(output_path))
    return output_path
