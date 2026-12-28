bl_info = {
    "name": "NEBRAS Blender Bridge",
    "author": "ClickLytics / NEBRAS",
    "version": (2, 1, 0),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar > NEBRAS",
    "description": "A token-authenticated local bridge for safe NEBRAS scene operations",
    "category": "System",
}

import bpy
import json
import os
import queue
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8765
_JOBS = queue.Queue()
_SERVER = None
_SERVER_THREAD = None


def _token_path():
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA", os.path.expanduser("~/AppData/Local"))
    else:
        root = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    return os.path.join(root, "NEBRAS", "config", "blender.token")


def _token():
    try:
        with open(_token_path(), "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def _vector(value, default):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return default
    return tuple(float(v) for v in value)


def _active_object(name):
    obj = bpy.data.objects.get(str(name))
    if obj is None:
        raise ValueError("Object not found: " + str(name))
    return obj


def _execute_operation(item):
    op = item.get("op")
    if op == "clear_scene":
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        return {"op": op, "result": "Scene objects cleared"}

    if op == "create_primitive":
        kind = item.get("type", "cube")
        location = _vector(item.get("location"), (0.0, 0.0, 0.0))
        scale = _vector(item.get("scale"), (1.0, 1.0, 1.0))
        rotation = _vector(item.get("rotation_deg"), (0.0, 0.0, 0.0))
        operators = {
            "cube": bpy.ops.mesh.primitive_cube_add,
            "uv_sphere": bpy.ops.mesh.primitive_uv_sphere_add,
            "ico_sphere": bpy.ops.mesh.primitive_ico_sphere_add,
            "cylinder": bpy.ops.mesh.primitive_cylinder_add,
            "plane": bpy.ops.mesh.primitive_plane_add,
            "torus": bpy.ops.mesh.primitive_torus_add,
            "cone": bpy.ops.mesh.primitive_cone_add,
        }
        if kind not in operators:
            raise ValueError("Unsupported primitive: " + str(kind))
        operators[kind](location=location)
        obj = bpy.context.object
        obj.name = str(item.get("name") or kind.title())[:80]
        obj.scale = scale
        obj.rotation_euler = tuple(__import__("math").radians(v) for v in rotation)
        return {"op": op, "object": obj.name}

    if op == "create_text":
        bpy.ops.object.text_add(location=_vector(item.get("location"), (0, 0, 0)))
        obj = bpy.context.object
        obj.name = str(item.get("name") or "NEBRAS Text")[:80]
        obj.data.body = str(item.get("text", "NEBRAS"))[:200]
        obj.data.size = max(0.01, min(float(item.get("size", 1.0)), 100.0))
        return {"op": op, "object": obj.name}

    if op == "create_material":
        name = str(item.get("name") or "NEBRAS Material")[:80]
        rgba = item.get("color", [0.2, 0.7, 0.9, 1.0])
        if not isinstance(rgba, (list, tuple)) or len(rgba) != 4:
            raise ValueError("Material color must be RGBA")
        color = tuple(max(0.0, min(1.0, float(v))) for v in rgba)
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
        mat.diffuse_color = color
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Metallic"].default_value = max(0.0, min(1.0, float(item.get("metallic", 0.0))))
            bsdf.inputs["Roughness"].default_value = max(0.0, min(1.0, float(item.get("roughness", 0.45))))
            emission = max(0.0, min(5.0, float(item.get("emission", 0.0))))
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = color
                bsdf.inputs["Emission Strength"].default_value = emission
        return {"op": op, "material": mat.name}

    if op == "assign_material":
        obj = _active_object(item.get("object"))
        mat = bpy.data.materials.get(str(item.get("material")))
        if mat is None:
            raise ValueError("Material not found: " + str(item.get("material")))
        if hasattr(obj.data, "materials"):
            if len(obj.data.materials):
                obj.data.materials[0] = mat
            else:
                obj.data.materials.append(mat)
        return {"op": op, "object": obj.name, "material": mat.name}

    if op == "add_modifier":
        obj = _active_object(item.get("object"))
        kind = item.get("type")
        if kind not in {"BEVEL", "SUBSURF", "SOLIDIFY", "ARRAY", "MIRROR"}:
            raise ValueError("Unsupported modifier: " + str(kind))
        mod = obj.modifiers.new(name="NEBRAS " + kind.title(), type=kind)
        if kind == "BEVEL":
            mod.width = max(0.0, min(float(item.get("width", 0.05)), 10.0))
            mod.segments = max(1, min(int(item.get("segments", 3)), 12))
        elif kind == "SUBSURF":
            mod.levels = max(1, min(int(item.get("levels", 2)), 4))
        elif kind == "SOLIDIFY":
            mod.thickness = max(0.001, min(float(item.get("width", 0.02)), 10.0))
        return {"op": op, "object": obj.name, "modifier": kind}

    if op == "add_camera":
        bpy.ops.object.camera_add(location=_vector(item.get("location"), (7, -7, 5)))
        camera = bpy.context.object
        camera.name = "NEBRAS Camera"
        camera.rotation_euler = tuple(__import__("math").radians(v) for v in _vector(item.get("rotation_deg"), (65, 0, 45)))
        camera.data.lens = max(10.0, min(float(item.get("lens", 50)), 300.0))
        bpy.context.scene.camera = camera
        return {"op": op, "object": camera.name}

    if op == "add_light":
        light_type = item.get("type", "AREA")
        if light_type not in {"AREA", "POINT", "SUN"}:
            raise ValueError("Unsupported light type")
        bpy.ops.object.light_add(type=light_type, location=_vector(item.get("location"), (4, -4, 5)))
        light = bpy.context.object
        light.name = "NEBRAS " + light_type.title() + " Light"
        light.data.energy = max(1.0, min(float(item.get("energy", 1000)), 100000.0))
        color = item.get("color", [1.0, 1.0, 1.0])
        if isinstance(color, (list, tuple)) and len(color) == 3:
            light.data.color = tuple(max(0.0, min(1.0, float(v))) for v in color)
        return {"op": op, "object": light.name}

    if op == "set_render":
        scene = bpy.context.scene
        scene.render.resolution_x = max(64, min(int(item.get("resolution_x", 1920)), 8192))
        scene.render.resolution_y = max(64, min(int(item.get("resolution_y", 1080)), 8192))
        scene.render.resolution_percentage = 100
        if hasattr(scene, "cycles"):
            scene.cycles.samples = max(1, min(int(item.get("samples", 64)), 4096))
        return {"op": op, "result": "Render settings updated"}

    if op == "save_project":
        path = os.path.abspath(str(item.get("filepath", "")))
        if not path.lower().endswith(".blend"):
            raise ValueError("Project path must end with .blend")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path)
        return {"op": op, "filepath": path}

    if op == "import_mesh":
        path = os.path.abspath(str(item.get("filepath", "")))
        if not os.path.isfile(path):
            raise ValueError("Mesh file not found: " + path)
        ext = os.path.splitext(path)[1].lower()
        if ext == ".obj":
            bpy.ops.wm.obj_import(filepath=path)
        elif ext in {".glb", ".gltf"}:
            bpy.ops.import_scene.gltf(filepath=path)
        else:
            raise ValueError("Unsupported mesh format: " + ext)
        imported = list(bpy.context.selected_objects)
        for obj in imported:
            if obj.type == "MESH":
                bpy.context.view_layer.objects.active = obj
                bpy.ops.object.shade_smooth()
        return {"op": op, "filepath": path, "objects": [o.name for o in imported]}

    if op == "export_fbx":
        path = os.path.abspath(str(item.get("filepath", "")))
        if not path.lower().endswith(".fbx"):
            raise ValueError("Export path must end with .fbx")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=path, use_selection=False, apply_unit_scale=True)
        return {"op": op, "filepath": path}

    raise ValueError("Unknown operation")


def _execute_recipe(recipe):
    operations = recipe.get("operations", [])
    results = []
    for item in operations:
        results.append(_execute_operation(item))
    return {"ok": True, "summary": recipe.get("summary", "Scene updated"), "results": results}


def _process_jobs():
    while True:
        try:
            job = _JOBS.get_nowait()
        except queue.Empty:
            break
        try:
            job["result"] = _execute_recipe(job["recipe"])
        except Exception as exc:
            job["result"] = {"ok": False, "error": str(exc), "trace": traceback.format_exc(limit=4)}
        finally:
            job["event"].set()
    return 0.15


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Keep Blender's console quiet during normal operation.
        return

    def _send(self, status, data):
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _authorized(self):
        token = _token()
        provided = self.headers.get("X-NEBRAS-Token", "")
        return bool(token) and provided == token

    def do_GET(self):
        if self.path != "/health":
            return self._send(404, {"ok": False, "error": "Not found"})
        if not self._authorized():
            return self._send(401, {"ok": False, "error": "Unauthorized"})
        return self._send(200, {"ok": True, "blender_version": bpy.app.version_string,
                                "bridge": "NEBRAS Blender Bridge", "port": PORT})

    def do_POST(self):
        if self.path != "/execute":
            return self._send(404, {"ok": False, "error": "Not found"})
        if not self._authorized():
            return self._send(401, {"ok": False, "error": "Unauthorized"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 256_000:
                return self._send(413, {"ok": False, "error": "Invalid request size"})
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("operations"), list):
                return self._send(400, {"ok": False, "error": "Invalid recipe"})
            event = threading.Event()
            job = {"recipe": data, "event": event, "result": None}
            _JOBS.put(job)
            if not event.wait(110):
                return self._send(504, {"ok": False, "error": "Blender operation timed out"})
            result = job["result"] or {"ok": False, "error": "No Blender result"}
            return self._send(200 if result.get("ok") else 400, result)
        except Exception as exc:
            return self._send(400, {"ok": False, "error": str(exc)})


def _start_server():
    global _SERVER, _SERVER_THREAD
    if _SERVER is not None:
        return
    _SERVER = ThreadingHTTPServer((HOST, PORT), _Handler)
    _SERVER.daemon_threads = True
    _SERVER_THREAD = threading.Thread(target=_SERVER.serve_forever, name="NEBRAS-Blender-Bridge", daemon=True)
    _SERVER_THREAD.start()
    if not bpy.app.timers.is_registered(_process_jobs):
        bpy.app.timers.register(_process_jobs, first_interval=0.15, persistent=True)


def _stop_server():
    global _SERVER, _SERVER_THREAD
    if _SERVER is not None:
        try:
            _SERVER.shutdown()
            _SERVER.server_close()
        except Exception:
            pass
        _SERVER = None
        _SERVER_THREAD = None
    try:
        if bpy.app.timers.is_registered(_process_jobs):
            bpy.app.timers.unregister(_process_jobs)
    except Exception:
        pass


class NEBRAS_PT_bridge_panel(bpy.types.Panel):
    bl_label = "NEBRAS Bridge"
    bl_idname = "NEBRAS_PT_bridge_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "NEBRAS"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Local bridge is enabled", icon="LINKED")
        layout.label(text="Host: 127.0.0.1 | Port: 8765")
        layout.label(text="Use the NEBRAS desktop app to send a scene plan.")


_CLASSES = (NEBRAS_PT_bridge_panel,)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    _start_server()


def unregister():
    _stop_server()
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass


if __name__ == "__main__":
    register()
