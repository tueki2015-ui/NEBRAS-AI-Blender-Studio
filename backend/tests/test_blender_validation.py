import pytest
from nebras.services.blender import (
    validate_recipe, simple_recipe_from_prompt, ensure_project_saved,
    parse_blender_version, MIN_BLENDER_VERSION,
)


def test_valid_cube_recipe_gets_safe_save_path():
    recipe = {"summary": "Cube", "operations": [
        {"op": "create_primitive", "type": "cube", "name": "Cube"},
        {"op": "save_project", "filename": "../../bad.blend"},
    ]}
    safe = validate_recipe(recipe)
    save = safe["operations"][1]
    assert save["filename"] == "bad.blend"
    assert save["filepath"].endswith("bad.blend")
    assert ".." not in save["filepath"].split("/Designs/")[-1]


def test_rejects_arbitrary_code_operation():
    with pytest.raises(ValueError):
        validate_recipe({"operations": [{"op": "run_python", "code": "import os"}]})


def test_rejects_unknown_primitive():
    with pytest.raises(ValueError):
        validate_recipe({"operations": [{"op": "create_primitive", "type": "monkey"}]})


def test_offline_room_template_exists():
    recipe = simple_recipe_from_prompt("صمم لي غرفة صغيرة")
    assert recipe and any(op["op"] == "save_project" for op in recipe["operations"])


def test_clear_scene_requires_explicit_permission():
    recipe = {"operations": [{"op": "clear_scene"}]}
    with pytest.raises(ValueError):
        validate_recipe(recipe)
    assert validate_recipe(recipe, allow_clear=True)["operations"][0]["op"] == "clear_scene"


def test_windows_path_segments_are_removed_from_save_name():
    safe = validate_recipe({"operations": [{"op": "save_project", "filename": "..\\..\\Desktop\\outside.blend"}]})
    op = safe["operations"][0]
    assert op["filename"] == "outside.blend"
    assert "Desktop" not in op["filepath"]


def test_scene_count_is_limited():
    with pytest.raises(ValueError):
        validate_recipe({"operations": [{"op": "clear_scene"}] * 36}, allow_clear=True)


def test_scene_plan_is_saved_by_default():
    recipe = ensure_project_saved({"summary": "Cyber Room", "operations": [{"op": "create_primitive", "type": "cube"}]}, "make a cyber room")
    assert recipe["operations"][-1] == {"op": "save_project", "filename": "JARVIS-Cyber-Room.blend"}


def test_user_can_explicitly_decline_save():
    recipe = {"summary": "No Save", "operations": [{"op": "create_primitive", "type": "cube"}]}
    assert ensure_project_saved(recipe, "create a cube but do not save") == recipe


def test_blender_531_version_is_parsed_fully():
    assert parse_blender_version("Blender 5.3.1\n") == (5, 3, 1)


def test_blender_53_is_the_minimum_supported_version():
    assert MIN_BLENDER_VERSION == (5, 3, 0)
    assert parse_blender_version("Blender 5.3.1") >= MIN_BLENDER_VERSION


def test_older_blender_version_is_below_minimum():
    assert parse_blender_version("Blender 4.5.0") < MIN_BLENDER_VERSION


def test_legacy_addon_declares_blender_53_minimum():
    import ast
    from pathlib import Path

    addon_path = Path(__file__).resolve().parents[2] / "resources" / "blender_addon" / "nebras_blender_bridge.py"
    module = ast.parse(addon_path.read_text(encoding="utf-8"))
    assignment = next(node for node in module.body if isinstance(node, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id == "bl_info" for target in node.targets
    ))
    info = ast.literal_eval(assignment.value)
    assert info["blender"] == (5, 3, 0)


def test_extension_manifest_declares_blender_53_minimum():
    import tomllib
    from pathlib import Path

    manifest_path = Path(__file__).resolve().parents[2] / "resources" / "blender_extension" / "blender_manifest.toml"
    manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["blender_version_min"] == "5.3.0"
    assert manifest["id"] == "nebras_blender_bridge"
