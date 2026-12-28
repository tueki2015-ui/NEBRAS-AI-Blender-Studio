from __future__ import annotations
import json
import re
from typing import Any
import httpx
from ..config import OLLAMA_MODEL, OLLAMA_URL, VISION_MODEL

BLENDER_SYSTEM_PROMPT = r"""You are the expert Blender 3D scene planner for NEBRAS
The user may write prompts in Arabic or English. Understand their intent accurately and convert it into one safe, detailed JSON scene plan.
Write the "summary" field in Arabic if the user prompt is in Arabic, otherwise in English.
Never output Python, scripts, shell commands, markdown, or explanations.
Schema: {"summary":"short summary","operations":[ ... ]}.
Allowed operations:
- {"op":"clear_scene"}
- {"op":"create_primitive","type":"cube|uv_sphere|ico_sphere|cylinder|plane|torus|cone","name":"...","location":[x,y,z],"scale":[x,y,z],"rotation_deg":[x,y,z]}
- {"op":"create_text","text":"...","name":"...","location":[x,y,z],"size":number}
- {"op":"create_material","name":"...","color":[r,g,b,a],"metallic":0..1,"roughness":0..1,"emission":0..5}
- {"op":"assign_material","object":"...","material":"..."}
- {"op":"add_modifier","object":"...","type":"BEVEL|SUBSURF|SOLIDIFY|ARRAY|MIRROR","width":number,"segments":integer,"levels":integer}
- {"op":"add_camera","location":[x,y,z],"rotation_deg":[x,y,z],"lens":number}
- {"op":"add_light","type":"AREA|POINT|SUN","location":[x,y,z],"energy":number,"color":[r,g,b]}
- {"op":"set_render","resolution_x":integer,"resolution_y":integer,"samples":integer}
- {"op":"save_project","filename":"safe_name.blend"}

Critical Rules:
1. Every "assign_material" MUST reference an exact "name" from a preceding "create_material" and an exact "name" from a preceding "create_primitive" or "create_text".
2. Every "add_modifier" MUST reference an exact "name" of an existing object.
3. Use realistic 3D spatial coordinates so objects sit cleanly on floors/surfaces without unwanted floating or clipping.
4. Keep operations between 1 and 35 items.
5. For a room, use a floor and four walls made from cubes, with a camera and lights.
6. Do not delete existing work unless the user explicitly asks to start a new scene.
7. Colors are linear RGBA values from 0 to 1. Return valid JSON with no trailing commas."""


async def ollama_health() -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            response.raise_for_status()
            models = response.json().get("models", [])
        return {"connected": True, "model": OLLAMA_MODEL,
                "model_available": any(m.get("name", "").split(":")[0] == OLLAMA_MODEL.split(":")[0] for m in models),
                "models": [m.get("name") for m in models]}
    except Exception as exc:
        return {"connected": False, "model": OLLAMA_MODEL, "model_available": False, "error": str(exc)}


async def describe_image(image_base64: str) -> str:
    payload = {
        "model": VISION_MODEL,
        "stream": False,
        "messages": [{
            "role": "user",
            "content": "صف هذه الصورة بالعربي باختصار كمرجع لتصميم ثلاثي الأبعاد: الأشكال، الألوان، الخامات، الإضاءة، الترتيب.",
            "images": [image_base64],
        }],
    }
    async with httpx.AsyncClient(timeout=300) as client:
        response = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        if response.status_code == 404:
            raise RuntimeError(f"Vision model missing. Run: ollama pull {VISION_MODEL}")
        response.raise_for_status()
        content = response.json().get("message", {}).get("content", "")
        return re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL).strip()


async def chat(message: str, learned_context: str = "") -> str:
    system_prompt = (
        "You are NEBRAS, an intelligent, concise desktop AI assistant. "
        "Reply in the same language the user uses (Arabic if the user writes in Arabic). "
        "Never claim a computer action happened unless a tool confirms it."
    )
    if learned_context:
        system_prompt += f"\n\nRelevant user preferences & past context:\n{learned_context}"

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ],
    }
    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        response.raise_for_status()
        content = response.json().get("message", {}).get("content", "")
        return re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL).strip()


def _extract_json(content: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Ollama did not return a JSON scene plan.")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("operations"), list):
        raise ValueError("Scene plan must contain an operations array.")
    return data


async def plan_blender_scene(
    prompt: str,
    learned_lessons: list[str] | None = None,
    previous_recipe: dict[str, Any] | None = None,
    error_feedback: str | None = None,
) -> dict[str, Any]:
    system_content = BLENDER_SYSTEM_PROMPT
    if learned_lessons:
        lessons_block = "\n".join(f"- {lesson}" for lesson in learned_lessons[:8])
        system_content += f"\n\nLessons learned from past runs (strictly follow these to avoid mistakes):\n{lessons_block}"

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": prompt},
    ]

    if previous_recipe and error_feedback:
        messages.append({"role": "assistant", "content": json.dumps(previous_recipe, ensure_ascii=False)})
        messages.append({
            "role": "user",
            "content": (
                f"The previous JSON plan failed with this exact error:\n{error_feedback}\n\n"
                "Analyze the mistake, fix the JSON scene plan completely, and return ONLY the corrected valid JSON."
            ),
        })

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "messages": messages,
        "options": {"temperature": 0.2},
    }
    async with httpx.AsyncClient(timeout=240) as client:
        response = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        response.raise_for_status()
        content = response.json().get("message", {}).get("content", "")
    return _extract_json(content)
