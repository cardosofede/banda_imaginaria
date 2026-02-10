"""MCP tool for PDF generation."""

from __future__ import annotations

from ..pdf_generator import generate_setlist_pdf


def generate_pdf(setlist_slug: str) -> str:
    """Generate a PDF from a setlist and return the output path."""
    path = generate_setlist_pdf(setlist_slug)
    return f"PDF generated: {path}"
