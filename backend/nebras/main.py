from __future__ import annotations
import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import db
from .config import APP_NAME, OLLAMA_MODEL
from .services import blender, mesh_gen, ollama, system

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = FastAPI(title=f"{APP_NAME} Local API", version="2.1.0-AR-AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "file://", "null"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class MessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)


class MemoryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    category: str = Field(default="note", max_length=40)


class ImageRequest(BaseModel):
    name: str = Field(default="image", max_length=120)
    image_base64: str = Field(min_length=1, max_length=14_000_000)


class BlenderDesignRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=4000)


@app.on_event("startup")
async def startup() -> None:
    db.init_db()
    db.log_event("NEBRAS self-learning Arabic backend initialized")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "app": APP_NAME, "version": "2.1.0", "time": datetime.now(timezone.utc).isoformat()}


@app.get("/api/system/vitals")
async def vitals() -> dict[str, Any]:
    return system.get_vitals()


@app.get("/api/system/time")
async def local_time() -> dict[str, str]:
    now = datetime.now().astimezone()
    return {"iso": now.isoformat(), "date": now.strftime("%A, %d %b %Y"), "time": now.strftime("%H:%M:%S"),
            "timezone": now.tzname() or "Local"}


@app.get("/api/ai/status")
async def ai_status() -> dict[str, Any]:
    result = await ollama.ollama_health()
    result["default_model"] = OLLAMA_MODEL
    return result


@app.post("/api/chat")
async def send_chat(request: MessageRequest) -> dict[str, str]:
    try:
        recent_memories = db.list_memories()[:5]
        context = "\n".join(f"- {m['content']}" for m in recent_memories)
        answer = await ollama.chat(request.message, learned_context=context)
        db.log_event("AI response completed")
        return {"response": answer, "model": OLLAMA_MODEL}
    except Exception as exc:
        db.log_event("AI request failed: " + str(exc)[:160], "error")
        raise HTTPException(status_code=503, detail=f"Ollama is unavailable: {exc}") from exc


@app.get("/api/memory")
def get_memory(q: str = "") -> dict[str, Any]:
    return {"items": db.list_memories(q)}


@app.post("/api/memory")
def create_memory(request: MemoryRequest) -> dict[str, Any]:
    item = db.add_memory(request.content, request.category)
    db.log_event("Memory saved")
    return item


@app.delete("/api/memory/{memory_id}")
def remove_memory(memory_id: int) -> dict[str, bool]:
    if not db.delete_memory(memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    db.log_event("Memory deleted")
    return {"deleted": True}


@app.post("/api/memory/image")
async def create_image_memory(request: ImageRequest) -> dict[str, Any]:
    try:
        description = await ollama.describe_image(request.image_base64)
        if not description:
            raise RuntimeError("The model returned an empty description")
    except Exception as exc:
        db.log_event("Image reading failed: " + str(exc)[:160], "error")
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    item = db.add_memory(f"{request.name}: {description}"[:8000], "image_reference")
    db.log_event("Image reference saved")
    return item


@app.get("/api/activity")
def get_activity() -> dict[str, Any]:
    return {"items": db.list_activity()}


@app.get("/api/blender/status")
async def blender_status() -> dict[str, Any]:
    bridge = await blender.bridge_status()
    return {"executable": blender.discover_blender(), "bridge": bridge,
            "ready": bool(bridge.get("connected"))}


@app.post("/api/blender/install-bridge")
async def blender_install_bridge() -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(blender.install_addon)
        db.log_event("Blender bridge addon installed; restart Blender to activate")
        return result
    except Exception as exc:
        db.log_event("Blender bridge installation failed: " + str(exc)[:160], "error")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/blender/launch")
async def blender_launch() -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(blender.launch_blender)
        db.log_event("Blender launch requested")
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/blender/generate-mesh")
async def blender_generate_mesh(request: ImageRequest) -> dict[str, Any]:
    bridge = await blender.bridge_status()
    if not bridge.get("connected"):
        raise HTTPException(status_code=409, detail="Blender bridge is not connected.")
    try:
        mesh_path = await asyncio.to_thread(mesh_gen.generate_mesh_from_image, request.image_base64)
        recipe = {
            "summary": f"Generated 3D mesh from {request.name}",
            "operations": [
                {"op": "import_mesh", "filepath": str(mesh_path)},
                {"op": "save_project", "filename": f"NEBRAS-Mesh-{mesh_path.parent.parent.name}.blend"},
            ],
        }
        result = await blender.execute_recipe(recipe, allow_clear=False)
        db.log_event(f"3D Mesh generated and imported: {mesh_path.name}")
        return {"ok": True, "mesh_path": str(mesh_path), "result": result}
    except Exception as exc:
        db.log_event("3D Mesh generation failed: " + str(exc)[:160], "error")
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@app.post("/api/blender/design")
async def blender_design(request: BlenderDesignRequest) -> dict[str, Any]:
    bridge = await blender.bridge_status()
    if not bridge.get("connected"):
        raise HTTPException(status_code=409, detail="Blender bridge is not connected. Install the bridge addon, open Blender, and try again.")

    prompt_lc = request.prompt.casefold()
    negated_clear = any(term in prompt_lc for term in (
        "don't clear", "do not clear", "dont clear", "لا تمسح", "لا تحذف", "بدون مسح"
    ))
    allow_clear = (not negated_clear) and any(term in prompt_lc for term in (
        "clear the scene", "clear scene", "start a new scene", "delete all objects",
        "start from scratch", "امسح المشهد", "افرغ المشهد", "ابدأ مشهد جديد", "ابدأ من الصفر"
    ))

    # استرجاع الدروس المستفادة من الأخطاء السابقة في قاعدة البيانات
    all_memories = db.list_memories()
    learned_lessons = [m["content"] for m in all_memories if m.get("category") == "learned_lesson"]
    references = [m["content"][:600] for m in all_memories if m.get("category") == "image_reference"]
    learned_lessons = [f"Style reference from the user's image: {r}" for r in references[:3]] + learned_lessons

    max_attempts = 3
    last_recipe: dict[str, Any] | None = None
    last_error: str | None = None
    used_fallback = False

    for attempt in range(1, max_attempts + 1):
        try:
            recipe = await ollama.plan_blender_scene(
                request.prompt,
                learned_lessons=learned_lessons,
                previous_recipe=last_recipe,
                error_feedback=last_error,
            )
            last_recipe = recipe
            recipe = blender.ensure_project_saved(recipe, request.prompt)
            result = await blender.execute_recipe(recipe, allow_clear=allow_clear)

            # إذا نجح بعد خطأ سابق، يحفظ الدرس المستفاد تلقائياً ليتعلم منه مستقبلاً
            if attempt > 1 and last_error:
                lesson_text = f"Avoid error '{last_error[:140]}' when planning scenes like '{request.prompt[:60]}'."
                db.add_memory(lesson_text, category="learned_lesson")
                db.log_event(f"AI self-corrected on attempt {attempt} and saved lesson")

            # حفظ ملخص التجربة الناجحة
            ops_count = len(recipe.get("operations", []))
            db.log_event(f"Blender scene updated ({ops_count} ops): " + str(recipe.get("summary", "scene"))[:100])
            return {
                "ok": True,
                "summary": recipe.get("summary", "Scene updated"),
                "attempts": attempt,
                "used_offline_template": used_fallback,
                "result": result,
            }
        except Exception as exc:
            last_error = str(exc)
            db.log_event(f"Attempt {attempt}/{max_attempts} failed, self-correcting: {last_error[:130]}", "warning")

    # إذا فشلت كل محاولات الذكاء الاصطناعي، نلجأ للقالب البسيط كحل أخير
    fallback_recipe = blender.simple_recipe_from_prompt(request.prompt)
    if fallback_recipe is not None:
        try:
            fallback_recipe = blender.ensure_project_saved(fallback_recipe, request.prompt)
            result = await blender.execute_recipe(fallback_recipe, allow_clear=allow_clear)
            db.log_event("Used offline fallback template after AI retries")
            return {
                "ok": True,
                "summary": fallback_recipe.get("summary", "Scene updated"),
                "used_offline_template": True,
                "result": result,
            }
        except Exception as fb_exc:
            raise HTTPException(status_code=400, detail=f"Blender rejected the scene plan: {fb_exc}") from fb_exc

    raise HTTPException(
        status_code=400,
        detail=f"AI could not produce a valid scene after {max_attempts} self-correction attempts. Last error: {last_error}",
    )
