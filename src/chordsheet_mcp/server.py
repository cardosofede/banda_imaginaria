"""FastMCP server for chord sheet management."""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from .tools.songs import list_songs, read_song, save_song, delete_song
from .tools.setlists import list_setlists, read_setlist, save_setlist
from .tools.generate import generate_pdf
from .tools.lyrics_processor import extract_lyrics_from_url, extract_lyrics_from_html, transpose_song_file, process_lyrics_pipeline
from .config import ollama_config

mcp = FastMCP("chordsheet", instructions="Manage chord sheets and generate PDF setlists.")


@mcp.tool()
def tool_list_songs() -> str:
    """List all songs in the library with title, artist, and key."""
    songs = list_songs()
    if not songs:
        return "No songs found."
    return json.dumps(songs, indent=2)


@mcp.tool()
def tool_read_song(slug: str) -> str:
    """Read a song's raw text content by its slug (filename without .txt)."""
    return read_song(slug)


@mcp.tool()
def tool_save_song(slug: str, content: str) -> str:
    """Create or update a song. Slug is the filename (without .txt). Content is the full text including YAML frontmatter."""
    return save_song(slug, content)


@mcp.tool()
def tool_delete_song(slug: str) -> str:
    """Delete a song by its slug."""
    return delete_song(slug)


@mcp.tool()
def tool_list_setlists() -> str:
    """List all available setlists with title, event, and song count."""
    setlists = list_setlists()
    if not setlists:
        return "No setlists found."
    return json.dumps(setlists, indent=2)


@mcp.tool()
def tool_read_setlist(slug: str) -> str:
    """Read a setlist's YAML content by its slug."""
    return read_setlist(slug)


@mcp.tool()
def tool_save_setlist(slug: str, content: str) -> str:
    """Create or update a setlist. Slug is the filename (without .yaml). Content is YAML with title, event, and songs list."""
    return save_setlist(slug, content)


@mcp.tool()
def tool_generate_pdf(setlist_slug: str) -> str:
    """Generate a styled PDF from a setlist. Returns the output file path."""
    return generate_pdf(setlist_slug)


@mcp.tool()
def tool_extract_lyrics_from_url(url: str, title: str = "", artist: str = "") -> str:
    """Extract lyrics and chords from a URL using Ollama AI. Returns formatted song content."""
    import asyncio
    import concurrent.futures
    import threading
    
    def run_async_in_thread():
        """Run the async function in a new thread with its own event loop."""
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        try:
            return new_loop.run_until_complete(extract_lyrics_from_url(url, title, artist))
        finally:
            new_loop.close()
    
    try:
        # Always run in a separate thread to avoid event loop conflicts
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_async_in_thread)
            result = future.result()
        return f"Successfully extracted lyrics:\n\n{result}"
    except Exception as e:
        return f"Error extracting lyrics: {str(e)}"


@mcp.tool() 
def tool_extract_lyrics_from_html(html_content: str, title: str = "", artist: str = "") -> str:
    """Extract lyrics and chords from HTML content using Ollama AI. Returns formatted song content."""
    import asyncio
    import concurrent.futures
    import threading
    
    def run_async_in_thread():
        """Run the async function in a new thread with its own event loop."""
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        try:
            return new_loop.run_until_complete(extract_lyrics_from_html(html_content, title, artist))
        finally:
            new_loop.close()
    
    try:
        # Always run in a separate thread to avoid event loop conflicts
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_async_in_thread)
            result = future.result()
        return f"Successfully processed HTML content:\n\n{result}"
    except Exception as e:
        return f"Error processing HTML: {str(e)}"


@mcp.tool()
def tool_transpose_song(slug: str, semitones: int) -> str:
    """Transpose an existing song by the specified number of semitones. Positive for up, negative for down."""
    try:
        # Read the original song
        original_content = read_song(slug)
        if "not found" in original_content.lower():
            return original_content
        
        # Transpose the song
        transposed_content = transpose_song_file(original_content, semitones)
        
        # Generate new slug for transposed version
        direction = "up" if semitones > 0 else "down"
        new_slug = f"{slug}-transposed-{abs(semitones)}-{direction}"
        
        # Save the transposed version
        save_result = save_song(new_slug, transposed_content)
        
        return f"Song transposed by {semitones} semitones and saved as '{new_slug}.txt'\n{save_result}"
    except Exception as e:
        return f"Error transposing song: {str(e)}"


@mcp.tool()
def tool_process_lyrics_complete(
    html_content: str, 
    title: str = "", 
    artist: str = "", 
    transpose_semitones: int = 0,
    save_slug: str = ""
) -> str:
    """Complete pipeline: extract lyrics from HTML, optionally transpose, and optionally save to library."""
    import asyncio
    import concurrent.futures
    import threading
    
    def run_async_in_thread():
        """Run the async function in a new thread with its own event loop."""
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        try:
            return new_loop.run_until_complete(process_lyrics_pipeline(
                html_content, title, artist, 
                transpose_semitones if transpose_semitones != 0 else None
            ))
        finally:
            new_loop.close()
    
    try:
        # Always run in a separate thread to avoid event loop conflicts
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_async_in_thread)
            result = future.result()
        
        # Save if slug provided
        if save_slug:
            save_result = save_song(save_slug, result)
            return f"Lyrics processed and saved as '{save_slug}.txt'\n{save_result}\n\nContent:\n{result}"
        else:
            return f"Lyrics processed successfully:\n\n{result}"
            
    except Exception as e:
        return f"Error processing lyrics: {str(e)}"


@mcp.tool()
def tool_get_ollama_config() -> str:
    """Get current Ollama configuration settings."""
    config = ollama_config.get_config()
    return json.dumps(config, indent=2)


@mcp.tool()
def tool_set_ollama_model(model_type: str, model_name: str) -> str:
    """
    Set a specific Ollama model for different tasks.
    
    Args:
        model_type: Type of model to set ('extraction', 'structure', 'default')
        model_name: Name of the Ollama model (e.g., 'gpt-oss:20b', 'nomic-embed-text:latest')
    """
    try:
        if model_type == "extraction":
            ollama_config.set_extraction_model(model_name)
            return f"Extraction model set to: {model_name}"
        elif model_type == "structure":
            ollama_config.set_structure_model(model_name)
            return f"Structure model set to: {model_name}"
        elif model_type == "default":
            ollama_config.set_default_model(model_name)
            return f"Default model set to: {model_name}"
        else:
            return f"Invalid model type. Use: extraction, structure, or default"
    except Exception as e:
        return f"Error setting model: {str(e)}"


@mcp.tool()
def tool_set_ollama_base_url(base_url: str) -> str:
    """Set the Ollama base URL (e.g., 'http://localhost:11434')."""
    try:
        ollama_config.set_base_url(base_url)
        return f"Ollama base URL set to: {base_url}"
    except Exception as e:
        return f"Error setting base URL: {str(e)}"


@mcp.tool()
def tool_configure_ollama(
    base_url: str = "",
    extraction_model: str = "",
    structure_model: str = "",
    default_model: str = ""
) -> str:
    """
    Configure multiple Ollama settings at once.
    
    Args:
        base_url: Ollama server URL (optional)
        extraction_model: Model for lyrics extraction (optional)
        structure_model: Model for song structuring (optional)  
        default_model: Default model name (optional)
    """
    try:
        updates = {}
        if base_url:
            updates["base_url"] = base_url
        if extraction_model:
            updates["extraction_model"] = extraction_model
        if structure_model:
            updates["structure_model"] = structure_model
        if default_model:
            updates["default_model"] = default_model
        
        if not updates:
            return "No configuration values provided"
        
        ollama_config.update_config(**updates)
        
        updated_config = ollama_config.get_config()
        return f"Configuration updated successfully:\n{json.dumps(updated_config, indent=2)}"
    except Exception as e:
        return f"Error updating configuration: {str(e)}"


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
