from __future__ import annotations
import os
import re
import math
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any
import httpx
from ..config import BLENDER_HOST, BLENDER_PORT, blender_token, designs_dir

ALLOWED_OPS = {
    "clear_scene", "create_primitive", "create_text", "create_material",
    "assign_material", "add_modifier", "add_camera", "add_light",
    "set_render", "save_project", "export_fbx", "import_mesh",
}
PRIMITIVES = {"cube", "uv_sphere", "ico_sphere", "cylinder", "plane", "torus", "cone"}
MODIFIERS = {"BEVEL", "SUBSURF", "SOLIDIFY", "ARRAY", "MIRROR"}
MIN_BLENDER_VERSION = (5, 3, 0)


def parse_blender_version(output: str) -> tuple[int, int, int]:
    """Extract the full Blender semantic version from --version output."""
    match = re.search(r"Blender\s+(\d+)\.(\d+)\.(\d+)", output)
    if not match:
        match = re.search(r"Blender\s+(\d+)\.(\d+)", output)
        if not match:
            raise RuntimeError("Could not determine Blender version from --version output.")
        return int(match.group(1)), int(match.group(2)), 0
    return tuple(int(part) for part in match.groups())


def _addon_source() -> Path:
    candidates = [
        Path(os.environ.get("NEBRAS_ADDON_PATH", "")),
        Path(__file__).resolve().parents[3] / "resources" / "blender_addon" / "nebras_blender_bridge.py",
        Path(getattr(__import__("sys"), "_MEIPASS", "")) / "resources" / "blender_addon" / "nebras_blender_bridge.py",
    ]
    for path in candidates:
        if str(path) not in ("", ".") and path.is_file():
            return path
    raise FileNotFoundError("Blender bridge addon file is missing from this installation.")


def discover_blender() -> str | None:
    env_path = os.getenv("NEBRAS_BLENDER_PATH")
    if env_path and Path(env_path).is_file():
        return str(Path(env_path))
    found = shutil.which("blender")
    if found:
        return found
    if os.name == "nt":
        roots = [Path(os.getenv("PROGRAMFILES", "C:/Program Files")) / "Blender Foundation"]
        roots.append(Path(os.getenv("LOCALAPPDATA", "C:/Users/Default/AppData/Local")) / "Programs" / "Blender Foundation")
        for root in roots:
            if root.exists():
                matches = sorted(root.glob("Blender */blender.exe"), reverse=True)
                if matches:
                    return str(matches[0])
    return None


def blender_version(blender_exe: str) -> str:
    result = subprocess.run([blender_exe, "--version"], capture_output=True, text=True, timeout=15)
    output = result.stdout + result.stderr
    major, minor, patch = parse_blender_version(output)
    return f"{major}.{minor}.{patch}"


def install_addon() -> dict[str, Any]:
    blender_exe = discover_blender()
    if not blender_exe:
        raise FileNotFoundError("Blender was not found. Install Blender in a standard location or make the blender executable available on PATH.")
    version = blender_version(blender_exe)
    version_tuple = parse_blender_version("Blender " + version)
    if version_tuple < MIN_BLENDER_VERSION:
        required = ".".join(str(part) for part in MIN_BLENDER_VERSION)
        raise RuntimeError(f"NEBRAS Blender Studio requires Blender {required} or newer. Found Blender {version}.")
    # Blender stores user scripts by major.minor, even when the installed app has a patch version.
    version_dir = f"{version_tuple[0]}.{version_tuple[1]}"
    addon_src = _addon_source()
    if os.name == "nt":
        base = Path(os.getenv("APPDATA", str(Path.home() / "AppData" / "Roaming")))
        addon_dir = base / "Blender Foundation" / "Blender" / version_dir / "scripts" / "addons"
    else:
        addon_dir = Path.home() / ".config" / "blender" / version_dir / "scripts" / "addons"
    addon_dir.mkdir(parents=True, exist_ok=True)
    target = addon_dir / "nebras_blender_bridge.py"
    shutil.copy2(addon_src, target)
    setup_script = f'''import bpy, sys\nfrom pathlib import Path\np = {str(addon_dir)!r}\nif p not in sys.path: sys.path.append(p)\ntry:\n    bpy.ops.preferences.addon_enable(module="nebras_blender_bridge")\n    bpy.ops.wm.save_userpref()\n    print("NEBRAS_BRIDGE_ENABLED")\nexcept Exception as exc:\n    print("NEBRAS_BRIDGE_ERROR:" + str(exc))\n    raise\n'''
    with tempfile.NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=False) as handle:
        handle.write(setup_script)
        setup_path = handle.name
    try:
        proc = subprocess.run([blender_exe, "--background", "--python", setup_path],
                              capture_output=True, text=True, timeout=90)
        output = proc.stdout + "\n" + proc.stderr
        if proc.returncode != 0 or "NEBRAS_BRIDGE_ENABLED" not in output:
            raise RuntimeError("Blender could not enable the bridge addon. " + output[-1200:])
    finally:
        Path(setup_path).unlink(missing_ok=True)
    return {"installed": True, "blender": blender_exe, "version": version,
            "minimum_version": "5.3.0",
            "addon_path": str(target), "restart_required": True}


def launch_blender() -> dict[str, Any]:
    blender_exe = discover_blender()
    if not blender_exe:
        raise FileNotFoundError("Blender was not found. Install it or configure its executable path.")
    subprocess.Popen([blender_exe], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
    return {"launched": True, "blender": blender_exe}


async def bridge_status() -> dict[str, Any]:
    headers = {"X-NEBRAS-Token": blender_token()}
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"http://{BLENDER_HOST}:{BLENDER_PORT}/health", headers=headers)
            response.raise_for_status()
            return {"connected": True, **response.json()}
    except Exception as exc:
        return {"connected": False, "error": str(exc)}


def validate_recipe(recipe: dict[str, Any], allow_clear: bool = False) -> dict[str, Any]:
    if not isinstance(recipe, dict) or not isinstance(recipe.get("operations"), list):
        raise ValueError("Invalid scene plan: operations array is required.")
    operations = recipe["operations"]
    if not operations or len(operations) > 35:
        raise ValueError("A scene plan must contain between 1 and 35 operations.")
    safe_ops: list[dict[str, Any]] = []
    for raw in operations:
        if not isinstance(raw, dict) or raw.get("op") not in ALLOWED_OPS:
            raise ValueError("Scene plan contains an unsupported operation.")
        op = dict(raw)
        if op["op"] == "clear_scene" and not allow_clear:
            raise ValueError("Clearing an existing Blender scene requires an explicit user request.")
        if op["op"] == "create_primitive" and op.get("type") not in PRIMITIVES:
            raise ValueError("Unsupported Blender primitive type.")
        if op["op"] == "add_modifier" and op.get("type") not in MODIFIERS:
            raise ValueError("Unsupported modifier type.")

        def safe_text(key: str, default: str, limit: int = 80) -> None:
            value = op.get(key, default)
            if not isinstance(value, str):
                raise ValueError(f"{key} must be text.")
            op[key] = value.strip()[:limit] or default

        def safe_vector(key: str, default: list[float], low: float, high: float) -> None:
            value = op.get(key, default)
            if not isinstance(value, (list, tuple)) or len(value) != 3:
                raise ValueError(f"{key} must contain three numbers.")
            out = []
            for part in value:
                number = float(part)
                if not math.isfinite(number):
                    raise ValueError(f"{key} contains a non-finite number.")
                out.append(max(low, min(high, number)))
            op[key] = out

        def safe_number(key: str, default: float, low: float, high: float) -> None:
            number = float(op.get(key, default))
            if not math.isfinite(number):
                raise ValueError(f"{key} must be finite.")
            op[key] = max(low, min(high, number))

        if op["op"] == "create_primitive":
            safe_text("name", str(op.get("type", "Object")).title())
            safe_vector("location", [0, 0, 0], -10000, 10000)
            safe_vector("scale", [1, 1, 1], 0.001, 1000)
            safe_vector("rotation_deg", [0, 0, 0], -36000, 36000)
        elif op["op"] == "create_text":
            safe_text("name", "NEBRAS Text")
            safe_text("text", "NEBRAS", 200)
            safe_vector("location", [0, 0, 0], -10000, 10000)
            safe_number("size", 1.0, 0.01, 100)
        elif op["op"] == "create_material":
            safe_text("name", "NEBRAS Material")
            color = op.get("color", [0.2, 0.7, 0.9, 1])
            if not isinstance(color, (list, tuple)) or len(color) != 4:
                raise ValueError("Material color must contain RGBA values.")
            op["color"] = [max(0.0, min(1.0, float(v))) for v in color]
            safe_number("metallic", 0, 0, 1)
            safe_number("roughness", 0.45, 0, 1)
            safe_number("emission", 0, 0, 5)
        elif op["op"] == "assign_material":
            safe_text("object", "Object")
            safe_text("material", "Material")
        elif op["op"] == "add_modifier":
            safe_text("object", "Object")
            safe_number("width", 0.05, 0, 10)
            safe_number("segments", 3, 1, 12)
            safe_number("levels", 2, 1, 4)
        elif op["op"] == "add_camera":
            safe_vector("location", [7, -7, 5], -10000, 10000)
            safe_vector("rotation_deg", [65, 0, 45], -36000, 36000)
            safe_number("lens", 50, 10, 300)
        elif op["op"] == "add_light":
            if op.get("type", "AREA") not in {"AREA", "POINT", "SUN"}:
                raise ValueError("Unsupported light type.")
            safe_vector("location", [4, -4, 5], -10000, 10000)
            safe_number("energy", 1000, 1, 100000)
            color = op.get("color", [1, 1, 1])
            if not isinstance(color, (list, tuple)) or len(color) != 3:
                raise ValueError("Light color must contain three values.")
            op["color"] = [max(0.0, min(1.0, float(v))) for v in color]
        elif op["op"] == "set_render":
            op["resolution_x"] = max(64, min(int(op.get("resolution_x", 1920)), 8192))
            op["resolution_y"] = max(64, min(int(op.get("resolution_y", 1080)), 8192))
            op["samples"] = max(1, min(int(op.get("samples", 64)), 4096))
        if op["op"] == "save_project":
            raw_name = str(op.get("filename", "NEBRAS-Scene.blend")).replace("\\", "/")
            filename = Path(raw_name).name
            if not filename.lower().endswith(".blend"):
                filename += ".blend"
            op["filepath"] = str((designs_dir() / filename).resolve())
            op["filename"] = filename
        if op["op"] == "import_mesh":
            raw_path = str(op.get("filepath", ""))
            p = Path(raw_path).resolve()
            if designs_dir().resolve() not in p.parents or not p.is_file():
                raise ValueError("Mesh file must exist inside NEBRAS Designs folder.")
            op["filepath"] = str(p)
        if op["op"] == "export_fbx":
            raw_name = str(op.get("filename", "NEBRAS-Scene.fbx")).replace("\\", "/")
            filename = Path(raw_name).name
            if not filename.lower().endswith(".fbx"):
                filename += ".fbx"
            op["filepath"] = str((designs_dir() / filename).resolve())
            op["filename"] = filename
        safe_ops.append(op)
    return {"summary": str(recipe.get("summary", "Blender scene"))[:300], "operations": safe_ops}


def ensure_project_saved(recipe: dict[str, Any], user_prompt: str) -> dict[str, Any]:
    """Ensure generated Blender work is saved unless the user explicitly declines."""
    prompt = user_prompt.casefold()
    if any(term in prompt for term in ("don't save", "do not save", "dont save", "لا تحفظ", "بدون حفظ")):
        return recipe
    operations = list(recipe.get("operations", []))
    save_ops = [op for op in operations if isinstance(op, dict) and op.get("op") == "save_project"]
    operations = [op for op in operations if not (isinstance(op, dict) and op.get("op") == "save_project")]
    if save_ops:
        operations.append(save_ops[-1])
    else:
        summary = str(recipe.get("summary", "NEBRAS Scene"))
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", summary).strip("-_")[:48] or "Scene"
        operations.append({"op": "save_project", "filename": f"NEBRAS-{slug}.blend"})
    if len(operations) > 35:
        operations = operations[:34] + [operations[-1]]
    recipe = dict(recipe)
    recipe["operations"] = operations
    return recipe


async def execute_recipe(recipe: dict[str, Any], allow_clear: bool = False) -> dict[str, Any]:
    safe_recipe = validate_recipe(recipe, allow_clear=allow_clear)
    headers = {"X-NEBRAS-Token": blender_token()}
    async with httpx.AsyncClient(timeout=130) as client:
        response = await client.post(f"http://{BLENDER_HOST}:{BLENDER_PORT}/execute",
                                     json=safe_recipe, headers=headers)
        response.raise_for_status()
        return response.json()


def simple_recipe_from_prompt(prompt: str) -> dict[str, Any] | None:
    """Small offline fallback; deliberately limited to simple blockout requests."""
    p = prompt.casefold()
    if any(word in p for word in ("room", "غرفة", "غرفه")):
        return {"summary": "Room blockout", "operations": [
            {"op": "create_primitive", "type": "plane", "name": "Room Floor", "location": [0, 0, 0], "scale": [4, 4, 1]},
            {"op": "create_primitive", "type": "cube", "name": "Back Wall", "location": [0, 4, 1.5], "scale": [4, .15, 1.5]},
            {"op": "create_primitive", "type": "cube", "name": "Left Wall", "location": [-4, 0, 1.5], "scale": [.15, 4, 1.5]},
            {"op": "create_primitive", "type": "cube", "name": "Right Wall", "location": [4, 0, 1.5], "scale": [.15, 4, 1.5]},
            {"op": "add_camera", "location": [7, -9, 6], "rotation_deg": [62, 0, 38], "lens": 50},
            {"op": "add_light", "type": "AREA", "location": [0, 0, 6], "energy": 1200, "color": [0.55, 0.8, 1]},
            {"op": "save_project", "filename": "NEBRAS-Room-Blockout.blend"}
        ]}
    if any(word in p for word in ("sphere", "ball", "كرة", "كورة")):
        return {"summary": "Sphere with a simple material", "operations": [
            {"op": "create_primitive", "type": "uv_sphere", "name": "NEBRAS Sphere", "location": [0, 0, 1], "scale": [1, 1, 1]},
            {"op": "create_material", "name": "Hologram Cyan", "color": [0.01, 0.65, 0.85, 1], "metallic": 0.35, "roughness": 0.25, "emission": 0.4},
            {"op": "assign_material", "object": "NEBRAS Sphere", "material": "Hologram Cyan"},
            {"op": "add_camera", "location": [4, -6, 3.5], "rotation_deg": [68, 0, 34], "lens": 55},
            {"op": "add_light", "type": "AREA", "location": [2, -3, 5], "energy": 900, "color": [0.3, 0.8, 1]},
            {"op": "save_project", "filename": "NEBRAS-Sphere.blend"}
        ]}
    if any(word in p for word in ("cube", "box", "مكعب")):
        return {"summary": "Basic cube scene", "operations": [
            {"op": "create_primitive", "type": "cube", "name": "NEBRAS Cube", "location": [0, 0, 1], "scale": [1, 1, 1]},
            {"op": "add_modifier", "object": "NEBRAS Cube", "type": "BEVEL", "width": 0.08, "segments": 3},
            {"op": "add_camera", "location": [4, -6, 3.5], "rotation_deg": [68, 0, 34], "lens": 55},
            {"op": "add_light", "type": "AREA", "location": [2, -3, 5], "energy": 900, "color": [0.8, 0.9, 1]},
            {"op": "save_project", "filename": "NEBRAS-Cube.blend"}
        ]}
    return None
