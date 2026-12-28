from __future__ import annotations
import os
import secrets
from pathlib import Path

APP_NAME = "NEBRAS"
OLLAMA_URL = os.getenv("NEBRAS_OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("NEBRAS_OLLAMA_MODEL", "qwen3:8b")
VISION_MODEL = os.getenv("NEBRAS_VISION_MODEL", "qwen3-vl:4b")
BLENDER_HOST = "127.0.0.1"
BLENDER_PORT = int(os.getenv("NEBRAS_BLENDER_PORT", "8765"))
API_HOST = "127.0.0.1"
API_PORT = int(os.getenv("NEBRAS_API_PORT", "8766"))


def user_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    else:
        base = Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_dir() -> Path:
    path = user_data_dir() / "config"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    path = user_data_dir() / "database"
    path.mkdir(parents=True, exist_ok=True)
    db = path / "nebras.sqlite3"
    legacy = path / "jarvis.sqlite3"
    if legacy.exists() and not db.exists():
        legacy.rename(db)
    return db


def designs_dir() -> Path:
    path = Path.home() / "Documents" / APP_NAME / "Designs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def blender_token() -> str:
    token_file = config_dir() / "blender.token"
    if token_file.exists():
        value = token_file.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_urlsafe(32)
    token_file.write_text(value, encoding="utf-8")
    try:
        token_file.chmod(0o600)
    except OSError:
        pass
    return value
