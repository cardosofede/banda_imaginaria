import os
from pathlib import Path
from typing import Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SONGS_DIR = BASE_DIR / "songs"
SETLISTS_DIR = BASE_DIR / "setlists"
OUTPUT_DIR = BASE_DIR / "output"
CONFIG_DIR = BASE_DIR / ".config"

# Ensure directories exist
SONGS_DIR.mkdir(exist_ok=True)
SETLISTS_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
CONFIG_DIR.mkdir(exist_ok=True)

# Default Ollama configuration
DEFAULT_OLLAMA_CONFIG = {
    "base_url": "http://localhost:11434",
    "extraction_model": "gpt-oss:20b",
    "structure_model": "gpt-oss:20b",
    "default_model": "gpt-oss:20b"
}

# Configuration file path
OLLAMA_CONFIG_FILE = CONFIG_DIR / "ollama_config.json"


class OllamaConfig:
    """Manage Ollama configuration settings."""
    
    def __init__(self):
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or use defaults."""
        import json
        
        if OLLAMA_CONFIG_FILE.exists():
            try:
                with open(OLLAMA_CONFIG_FILE, 'r') as f:
                    config = json.load(f)
                # Merge with defaults to ensure all keys exist
                merged_config = DEFAULT_OLLAMA_CONFIG.copy()
                merged_config.update(config)
                return merged_config
            except (json.JSONDecodeError, OSError):
                pass
        
        return DEFAULT_OLLAMA_CONFIG.copy()
    
    def save_config(self) -> None:
        """Save current configuration to file."""
        import json
        
        try:
            with open(OLLAMA_CONFIG_FILE, 'w') as f:
                json.dump(self._config, f, indent=2)
        except OSError as e:
            raise ValueError(f"Failed to save configuration: {e}")
    
    def get_base_url(self) -> str:
        """Get Ollama base URL."""
        return os.getenv("OLLAMA_BASE_URL", self._config["base_url"])
    
    def get_extraction_model(self) -> str:
        """Get model name for lyrics extraction."""
        return os.getenv("OLLAMA_EXTRACTION_MODEL", self._config["extraction_model"])
    
    def get_structure_model(self) -> str:
        """Get model name for song structuring.""" 
        return os.getenv("OLLAMA_STRUCTURE_MODEL", self._config["structure_model"])
    
    def get_default_model(self) -> str:
        """Get default model name."""
        return os.getenv("OLLAMA_DEFAULT_MODEL", self._config["default_model"])
    
    def set_base_url(self, url: str) -> None:
        """Set Ollama base URL."""
        self._config["base_url"] = url
        self.save_config()
    
    def set_extraction_model(self, model: str) -> None:
        """Set model for lyrics extraction."""
        self._config["extraction_model"] = model
        self.save_config()
    
    def set_structure_model(self, model: str) -> None:
        """Set model for song structuring."""
        self._config["structure_model"] = model
        self.save_config()
    
    def set_default_model(self, model: str) -> None:
        """Set default model."""
        self._config["default_model"] = model
        self.save_config()
    
    def get_config(self) -> Dict[str, Any]:
        """Get current configuration."""
        return {
            "base_url": self.get_base_url(),
            "extraction_model": self.get_extraction_model(),
            "structure_model": self.get_structure_model(),
            "default_model": self.get_default_model()
        }
    
    def update_config(self, **kwargs) -> None:
        """Update multiple configuration values."""
        valid_keys = ["base_url", "extraction_model", "structure_model", "default_model"]
        
        for key, value in kwargs.items():
            if key not in valid_keys:
                raise ValueError(f"Invalid configuration key: {key}")
            self._config[key] = value
        
        self.save_config()


# Global configuration instance
ollama_config = OllamaConfig()
