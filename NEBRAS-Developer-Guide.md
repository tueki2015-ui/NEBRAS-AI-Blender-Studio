# J.A.R.V.I.S. Developer Guide

## Architecture

```text
React UI (Electron renderer)
          |
          | HTTP to loopback :8766
          v
FastAPI backend (local sidecar)
    |              |                  |
    |              |                  +-- SQLite: memories and activity
    |              +-- Ollama REST API (127.0.0.1:11434)
    +-- Blender Bridge HTTP client
                        |
                        | authenticated loopback :8765
                        v
             Blender 5.3+ Python add-on / Extension
             - HTTP worker thread
             - queue to Blender main-thread timer
             - bpy scene operations
```

The Electron renderer uses context isolation, a sandboxed renderer and no Node integration. Native window controls are exposed through a narrow preload bridge.

## Blender compatibility

The supported minimum is Blender 5.3.0; the primary target environment is Blender 5.3.1. The JARVIS-managed installer uses the legacy add-on folder for silent setup, which Blender 5.3 continues to support. A modern Extension package is also provided under `resources/blender_extension/` for manual installation via Preferences > Get Extensions > Install from Disk. The Extension manifest declares `blender_version_min = "5.3.0"`.

## Blender operation pipeline

1. User submits a natural-language brief from Blender Studio.
2. FastAPI asks the configured local Ollama model for a JSON recipe.
3. Backend accepts only a finite allow-list of operation names and object types.
4. Save/export file names are reduced to basenames and placed in `Documents/JARVIS/Designs`.
5. Backend sends the recipe to Blender over loopback with a random per-user token.
6. The add-on's HTTP thread queues the job. A Blender timer executes `bpy` operations on Blender's main thread.
7. The bridge returns a structured result, including save paths when requested.

No arbitrary Python source is transported or evaluated. Add new scene capabilities by adding a small operation with explicit schema validation in `backend/nebras/services/blender.py` and a matching implementation in `resources/blender_addon/nebras_blender_bridge.py`.

## Local API

- `GET /api/health`
- `GET /api/system/vitals`
- `GET /api/system/time`
- `GET /api/ai/status`
- `POST /api/chat` - `{ "message": "..." }`
- `GET /api/blender/status`
- `POST /api/blender/install-bridge`
- `POST /api/blender/launch`
- `POST /api/blender/design` - `{ "prompt": "..." }`
- `GET /api/memory?q=...`
- `POST /api/memory` - `{ "content": "...", "category": "note" }`
- `DELETE /api/memory/{id}`
- `GET /api/activity`

The backend is intended to be launched only by the desktop app and binds to loopback.

## Add-on protocol

- `GET http://127.0.0.1:8765/health`
- `POST http://127.0.0.1:8765/execute`
- Authentication header: `X-JARVIS-Token`
- Token source: `%LOCALAPPDATA%/JARVIS/config/blender.token` on Windows.
- Requests are size-limited and the add-on queues all Blender API work onto its timer callback.

## Database

SQLite lives under `%LOCALAPPDATA%/JARVIS/database/jarvis.sqlite3`. Memory and activity are kept separate from installation files so application upgrades do not overwrite personal data.

## Build details

`Build-NEBRAS.cmd` runs PyInstaller for `backend/entry.py`, then Vite, then Electron Builder NSIS. GitHub Actions uses Windows x64, Python 3.11 and Node 24. Keep dependency versions pinned and refresh the workflow after dependency compatibility testing.

## Current extension points

- Blender geometry: add schema-checked operations for curves, mesh edits, bevel profile setup, UV work, armatures and shape keys.
- VRChat pipeline: add a deliberate avatar validation stage for Humanoid hierarchy, materials, PhysBones, performance rank, SDK and expression parameters. Do not claim automatic VRChat compliance until tested inside Unity/SDK.
- Voice: add a local wake-word + VAD + speech-to-text + TTS pipeline with explicit microphone permissions.
- Computer vision: run MediaPipe inference in a separate worker and pass gesture events through a typed queue.
- Production installer: add first-run component setup, signature/checksum validation and an updater before public distribution.

## Error handling

Expected unavailable services return HTTP error codes with actionable messages. Activity rows are stored locally. Never log raw memory contents, credentials, bridge tokens or full user prompts in diagnostic logs.
