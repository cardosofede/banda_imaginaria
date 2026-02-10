"""Ollama integration with Pydantic AI for lyrics and chords processing."""

from __future__ import annotations

import re
import json
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.providers.openai import OpenAIProvider
import httpx


class ChordInfo(BaseModel):
    """Information about a chord."""
    name: str = Field(description="Chord name (e.g., 'G', 'B7', 'Em')")
    position: int = Field(description="Position in the line where chord appears")


class ChordLine(BaseModel):
    """A line containing chords."""
    chords: List[ChordInfo] = Field(description="List of chords in this line")
    lyrics: str = Field(description="Lyrics text below the chords")


class SongSection(BaseModel):
    """A section of a song (verse, chorus, bridge, etc.)."""
    type: str = Field(description="Section type (verse, chorus, bridge, intro, etc.)")
    lines: List[ChordLine] = Field(description="Lines in this section")


class SimpleSongStructure(BaseModel):
    """Simplified song structure for easier AI generation."""
    title: str = Field(description="Song title", default="Unknown Title")
    artist: str = Field(description="Artist name", default="Unknown Artist")  
    key: str = Field(description="Song key (e.g., C, G, Am, etc.)", default="C")
    capo: Optional[str] = Field(description="Capo position if any", default=None)
    content: str = Field(description="Full song content with chords and lyrics")




class LyricsExtractor:
    """Extract and process lyrics/chords from HTML using Ollama."""
    
    def __init__(self, ollama_base_url: str = "http://localhost:11434", extraction_model: str = "llama3.2", structure_model: str = "llama3.2"):
        # Set up environment variables to make OpenAI provider point to Ollama
        import os
        os.environ['OPENAI_BASE_URL'] = f"{ollama_base_url}/v1"
        os.environ['OPENAI_API_KEY'] = "dummy"  # Ollama doesn't need a real API key
        
        # Agent for extracting text from HTML  
        self.extraction_agent = Agent(
            model=f"openai:{extraction_model}",
            system_prompt="""You are a lyrics and chords extractor. 
            Extract only the song lyrics and chord notations from HTML content.
            Remove all HTML tags, advertisements, navigation, and other non-song content.
            Keep the chord symbols and lyrics in their original layout.
            Return only the clean text with chords above lyrics."""
        )
        
        # Agent for structuring the extracted content
        self.structure_agent = Agent(
            model=f"openai:{structure_model}",
            output_type=SimpleSongStructure,
            system_prompt="""You are a song structure analyzer that formats chord sheets.
            Parse the provided lyrics and chords text and return:
            - title: The song title 
            - artist: The artist name
            - key: The musical key (analyze chords to determine, default to 'C')
            - capo: Capo position if mentioned (optional)
            - content: Clean song content following these STRICT rules:
            
            FORMATTING RULES:
            1. NO guitar tablature (E|, B|, G|, D|, A|, E| notation) - REMOVE completely
            2. NO Spanish text like "tonalidad", "Parte", etc. - use English section names
            3. Chords must be on separate lines ABOVE the lyrics they belong to
            4. Use English section names: [Verse], [Chorus], [Bridge], [Intro], [Outro]
            5. Format like this example:
            
            [Verse 1]
            Am           G                   C
            I was scared of dentists and the dark
            Am                      G
            I was scared of pretty girls
                  C
            And starting conversations
            
            Keep it clean and readable with proper chord-to-lyric alignment."""
        )
    
    async def extract_from_html(self, html_content: str) -> str:
        """Extract clean lyrics and chords from HTML."""
        result = await self.extraction_agent.run(
            f"Extract lyrics and chords from this HTML content:\n\n{html_content}"
        )
        return result.output
    
    async def structure_song(self, raw_text: str, title: str = "", artist: str = "") -> SimpleSongStructure:
        """Structure the raw lyrics/chords text into a SongStructure."""
        prompt = f"Parse this song text into structured format:\n\n{raw_text}"
        if title:
            prompt += f"\n\nTitle: {title}"
        if artist:
            prompt += f"\nArtist: {artist}"
        
        # Add fallback values for required fields
        prompt += "\n\nEnsure all required fields are provided. Use sensible defaults if information is missing."
            
        result = await self.structure_agent.run(prompt)
        return result.output


class ChordTransposer:
    """Transpose chords by semitones."""
    
    # Chromatic scale
    CHROMATIC_SCALE = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    
    # Alternative notation mapping
    ENHARMONIC_MAP = {
        'Db': 'C#', 'Eb': 'D#', 'Gb': 'F#', 'Ab': 'G#', 'Bb': 'A#'
    }
    
    @classmethod
    def transpose_chord(cls, chord: str, semitones: int) -> str:
        """Transpose a single chord by the specified number of semitones."""
        if not chord:
            return chord
            
        # Extract the root note and the rest of the chord
        match = re.match(r'^([A-G][#b]?)(.*)', chord)
        if not match:
            return chord
            
        root, suffix = match.groups()
        
        # Normalize enharmonic equivalents
        if root in cls.ENHARMONIC_MAP:
            root = cls.ENHARMONIC_MAP[root]
        
        # Find current position in chromatic scale
        if root not in cls.CHROMATIC_SCALE:
            return chord
            
        current_index = cls.CHROMATIC_SCALE.index(root)
        
        # Calculate new position
        new_index = (current_index + semitones) % 12
        new_root = cls.CHROMATIC_SCALE[new_index]
        
        return new_root + suffix
    
    @classmethod
    def transpose_song_structure(cls, song: SongStructure, semitones: int) -> SongStructure:
        """Transpose all chords in a song structure."""
        transposed_sections = []
        
        for section in song.sections:
            transposed_lines = []
            for line in section.lines:
                transposed_chords = []
                for chord_info in line.chords:
                    new_chord = cls.transpose_chord(chord_info.name, semitones)
                    transposed_chords.append(ChordInfo(
                        name=new_chord,
                        position=chord_info.position
                    ))
                transposed_lines.append(ChordLine(
                    chords=transposed_chords,
                    lyrics=line.lyrics
                ))
            transposed_sections.append(SongSection(
                type=section.type,
                lines=transposed_lines
            ))
        
        # Update key if present
        new_key = song.key
        if song.key:
            # Try to transpose the key
            key_match = re.match(r'^([A-G][#b]?)', song.key)
            if key_match:
                root_key = key_match.group(1)
                new_root = cls.transpose_chord(root_key, semitones)
                new_key = song.key.replace(root_key, new_root, 1)
        
        return SongStructure(
            title=song.title,
            artist=song.artist,
            key=new_key,
            capo=song.capo,
            sections=transposed_sections
        )


class SongFormatter:
    """Format song structure into the target text format."""
    
    @classmethod
    def format_to_text(cls, song: SimpleSongStructure) -> str:
        """Format SimpleSongStructure into the target text format matching the example."""
        lines = []
        
        # YAML frontmatter
        lines.append("---")
        lines.append(f"title: {song.title}")
        lines.append(f"artist: {song.artist}")
        lines.append(f"key: {song.key}")
        if song.capo:
            lines.append(f"capo: {song.capo}")
        lines.append("layout: standard")
        lines.append("notes:")
        lines.append("---")
        lines.append("")
        
        # Add the content directly
        lines.append(song.content)
        
        return "\n".join(lines)
    
    @classmethod
    def _create_chord_line(cls, chords: List[ChordInfo], lyrics: str) -> str:
        """Create a chord line positioned above lyrics."""
        if not chords:
            return ""
        
        # Create a line with chords positioned above lyrics
        chord_line = [" "] * len(lyrics) if lyrics else []
        
        for chord in chords:
            chord_name = chord.name
            pos = min(chord.position, len(chord_line))
            
            # Ensure we have enough space
            while len(chord_line) < pos + len(chord_name):
                chord_line.append(" ")
            
            # Place chord
            for i, char in enumerate(chord_name):
                if pos + i < len(chord_line):
                    chord_line[pos + i] = char
        
        return "".join(chord_line).rstrip()