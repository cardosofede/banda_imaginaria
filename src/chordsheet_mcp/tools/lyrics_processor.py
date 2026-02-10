"""Tools for processing lyrics and chords from HTML sources using Ollama."""

from __future__ import annotations

import asyncio
from typing import Optional
from bs4 import BeautifulSoup
import requests
from newspaper import Article
from ..ollama_client import LyricsExtractor, ChordTransposer, SongFormatter, SimpleSongStructure
from ..config import ollama_config


async def extract_lyrics_from_html(html_content: str, title: str = "", artist: str = "") -> str:
    """
    Extract and structure lyrics/chords from HTML content using Ollama.
    
    Args:
        html_content: Raw HTML content containing lyrics and chords
        title: Optional song title
        artist: Optional artist name
        
    Returns:
        Formatted song text in the target format
    """
    extractor = LyricsExtractor(
        ollama_config.get_base_url(),
        ollama_config.get_extraction_model(),
        ollama_config.get_structure_model()
    )
    
    # Step 1: Extract clean text from HTML
    clean_text = await extractor.extract_from_html(html_content)
    
    # Step 2: Structure the content
    song_structure = await extractor.structure_song(clean_text, title, artist)
    
    # Step 3: Format to target text format
    formatted_text = SongFormatter.format_to_text(song_structure)
    
    return formatted_text


async def extract_lyrics_from_url(url: str, title: str = "", artist: str = "") -> str:
    """
    Extract and structure lyrics/chords from a URL using langextract + Ollama.
    
    Args:
        url: URL to fetch lyrics from
        title: Optional song title
        artist: Optional artist name
        
    Returns:
        Formatted song text in the target format
    """
    try:
        # Use newspaper3k for intelligent content extraction
        article = Article(url)
        
        def download_and_parse():
            article.download()
            article.parse()
            return article.text
        
        # Extract main content using newspaper3k
        clean_text = await asyncio.get_event_loop().run_in_executor(
            None, download_and_parse
        )
        
        if not clean_text:
            # Fallback to manual extraction if newspaper3k fails
            response = requests.get(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Focus on main chord/lyrics content areas
            main_content = soup.find(['div', 'section', 'main'], class_=lambda x: x and any(
                keyword in x.lower() for keyword in ['cifra', 'chord', 'lyric', 'song', 'tab']
            ))
            
            clean_text = main_content.get_text() if main_content else soup.get_text()
        
        # Now use LLM only for structuring the clean text
        return await extract_lyrics_from_clean_text(clean_text, title, artist)
        
    except Exception as e:
        raise ValueError(f"Failed to process content: {e}")


async def extract_lyrics_from_clean_text(clean_text: str, title: str = "", artist: str = "") -> str:
    """
    Structure clean lyrics/chords text using Ollama.
    
    Args:
        clean_text: Already cleaned text content containing lyrics and chords
        title: Optional song title
        artist: Optional artist name
        
    Returns:
        Formatted song text in the target format
    """
    extractor = LyricsExtractor(
        ollama_config.get_base_url(),
        ollama_config.get_extraction_model(),
        ollama_config.get_structure_model()
    )
    
    # Structure the content directly (skip HTML extraction step)
    song_structure = await extractor.structure_song(clean_text, title, artist)
    
    # Format to target text format
    formatted_text = SongFormatter.format_to_text(song_structure)
    
    return formatted_text


def transpose_song_file(song_content: str, semitones: int) -> str:
    """
    Transpose an existing song file by the specified number of semitones.
    
    Args:
        song_content: Original song content in the target format
        semitones: Number of semitones to transpose (positive for up, negative for down)
        
    Returns:
        Transposed song content in the same format
    """
    # Parse the existing content to extract structured data
    # This is a simplified parser - you might want to make this more robust
    lines = song_content.split('\n')
    
    # Extract metadata from YAML frontmatter
    in_frontmatter = False
    frontmatter = {}
    content_start = 0
    
    for i, line in enumerate(lines):
        if line.strip() == '---':
            if not in_frontmatter:
                in_frontmatter = True
            else:
                content_start = i + 1
                break
        elif in_frontmatter and ':' in line:
            key, value = line.split(':', 1)
            frontmatter[key.strip()] = value.strip()
    
    # Create a simple song structure for transposition
    sections = []
    current_section_lines = []
    current_section_type = "unknown"
    
    for line in lines[content_start:]:
        if line.strip().startswith('[') and line.strip().endswith(']'):
            # Save previous section
            if current_section_lines:
                sections.append({
                    'type': current_section_type,
                    'lines': current_section_lines
                })
            # Start new section
            current_section_type = line.strip()[1:-1].lower()
            current_section_lines = []
        else:
            current_section_lines.append(line)
    
    # Save last section
    if current_section_lines:
        sections.append({
            'type': current_section_type,
            'lines': current_section_lines
        })
    
    # Transpose chords in content
    transposed_lines = []
    
    # Rebuild frontmatter
    transposed_lines.append("---")
    for key, value in frontmatter.items():
        if key == 'key' and value:
            # Transpose the key
            transposed_key = ChordTransposer.transpose_chord(value, semitones)
            transposed_lines.append(f"{key}: {transposed_key}")
        else:
            transposed_lines.append(f"{key}: {value}")
    transposed_lines.append("---")
    transposed_lines.append("")
    
    # Process sections
    for section in sections:
        if section['type'] != 'unknown':
            transposed_lines.append(f"[{section['type'].title()}]")
        
        for line in section['lines']:
            if line.strip():
                # Check if this line contains chords (simple heuristic)
                if any(chord in line for chord in ['A', 'B', 'C', 'D', 'E', 'F', 'G']) and \
                   not any(line.lower().startswith(word) for word in ['the', 'and', 'you', 'i', 'me', 'my']):
                    # This might be a chord line, transpose chords
                    transposed_line = transpose_chord_line(line, semitones)
                    transposed_lines.append(transposed_line)
                else:
                    # This is likely lyrics
                    transposed_lines.append(line)
            else:
                transposed_lines.append(line)
        
        transposed_lines.append("")
    
    return '\n'.join(transposed_lines)


def transpose_chord_line(line: str, semitones: int) -> str:
    """Transpose chords in a single line."""
    import re
    
    # Pattern to match chord symbols
    chord_pattern = r'\b([A-G][#b]?(?:maj|min|m|M|dim|aug|sus|add|\d)*(?:/[A-G][#b]?)?)\b'
    
    def transpose_match(match):
        chord = match.group(1)
        return ChordTransposer.transpose_chord(chord, semitones)
    
    return re.sub(chord_pattern, transpose_match, line)


async def process_lyrics_pipeline(
    html_content: str,
    title: str = "",
    artist: str = "",
    transpose_semitones: Optional[int] = None
) -> str:
    """
    Complete pipeline for processing lyrics from HTML to final format.
    
    Args:
        html_content: Raw HTML content
        title: Song title
        artist: Artist name
        transpose_semitones: Optional transposition in semitones
        
    Returns:
        Final formatted song text, optionally transposed
    """
    # Step 1: Extract and structure
    formatted_song = await extract_lyrics_from_html(html_content, title, artist)
    
    # Step 2: Transpose if requested
    if transpose_semitones is not None and transpose_semitones != 0:
        formatted_song = transpose_song_file(formatted_song, transpose_semitones)
    
    return formatted_song