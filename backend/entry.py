import os
import sys

import uvicorn


def ensure_streams() -> None:
    """The windowed Windows exe has no stdout/stderr; send them to a log file."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    base = os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME") or os.path.expanduser("~")
    folder = os.path.join(base, "NEBRAS", "logs")
    os.makedirs(folder, exist_ok=True)
    log = open(os.path.join(folder, "backend.log"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log


if __name__ == "__main__":
    ensure_streams()
    uvicorn.run("nebras.main:app", host="127.0.0.1", port=int(os.getenv("NEBRAS_API_PORT", "8766")), log_level="warning")
