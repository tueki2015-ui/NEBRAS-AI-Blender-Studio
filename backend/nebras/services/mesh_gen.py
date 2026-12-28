from __future__ import annotations
import base64
import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from ..config import designs_dir

def find_triposr() -> tuple[Path, Path] | None:
    env_dir = os.getenv("NEBRAS_TRIPOSR_DIR")
    candidates = [Path(env_dir)] if env_dir else []
    candidates += [
        Path.home() / "Desktop" / "JARVIS" / "TripoSR",
        Path.home() / "Desktop" / "TripoSR",
        Path(__file__).resolve().parents[3] / "TripoSR",
        Path(__file__).resolve().parents[4] / "TripoSR",
    ]
    for folder in candidates:
        run_py = folder / "run.py"
        venv_py = folder / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if run_py.is_file() and venv_py.is_file():
            return folder, venv_py
    return None

def generate_mesh_from_image(image_base64: str) -> Path:
    found = find_triposr()
    if not found:
        raise FileNotFoundError(
            "TripoSR is not installed yet. Clone TripoSR next to the project folder and create its venv."
        )
    repo_dir, python_exe = found
    clean_b64 = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
    raw_bytes = base64.b64decode(clean_b64)

    job_id = uuid.uuid4().hex[:8]
    out_dir = designs_dir() / f"mesh_{job_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(raw_bytes)
        tmp_img = Path(tmp.name)

    try:
        proc = subprocess.run(
            [str(python_exe), "run.py", str(tmp_img), "--output-dir", str(out_dir)],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=300,
        )
        mesh_file = out_dir / "0" / "mesh.obj"
        if proc.returncode != 0 or not mesh_file.is_file():
            raise RuntimeError("TripoSR failed: " + (proc.stderr or proc.stdout)[-600:])
        return mesh_file.resolve()
    finally:
        tmp_img.unlink(missing_ok=True)
