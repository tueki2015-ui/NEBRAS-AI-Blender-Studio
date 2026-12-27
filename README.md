# J.A.R.V.I.S. 2.0 - ClickLytics

A local-first Windows desktop assistant prototype with a real Blender integration path. The Blender Studio feature converts a natural-language brief into a restricted scene recipe and executes the recipe through the JARVIS Blender Bridge add-on. It does **not** execute arbitrary AI-generated Python.

## Current working scope

- Electron desktop shell with a frameless dark/cyan interface.
- FastAPI backend bound to `127.0.0.1:8766`.
- Real CPU, RAM, disk, battery and network telemetry through `psutil`.
- Local Ollama connection check and chat endpoint (default model: `qwen3.5:4b`).
- Blender executable discovery, bridge add-on installer, Blender launcher, and local authenticated bridge.
- Scene recipes for primitives, text, materials, material assignment, selected modifiers, camera, lights, render resolution and save/export.
- Local SQLite notes and activity records.
- Electron Builder NSIS configuration and Windows GitHub Actions workflow.

## Important limitations - do not skip

This is an initial integrated build, not yet the full feature-complete product described in the original specification. The current Blender creator is strongest at scene blockouts, simple props, room layouts, presentation lighting and basic stylized prototypes. It does not yet produce production-ready topology, finished anime characters, UVs, texture painting, facial rigs, cloth, hair physics or automatic VRChat avatar compliance. Those require additional Blender workflows and validation.

The current source does not bundle Blender, Ollama, Qwen weights, Faster-Whisper, Piper, webcam hand tracking or weather services. Blender and Ollama must be installed separately. The installer recipe packages the JARVIS desktop and backend only. A Windows build and clean-machine installer test have not been run in this Linux authoring environment.

The interface labels unavailable services explicitly; the weather slot is not connected and voice/hand tracking are not implemented yet.

## Run in development

Requirements for a developer workstation:

- Windows 10/11 x64 recommended for final packaging.
- Python 3.11 x64.
- Node.js 24 x64 and npm (the UI is pinned to Vite 8 / React 19).
- Blender 5.3.0 or newer (tested target: 5.3.1).
- Ollama installed and running for AI scene planning; pull `qwen3.5:4b` in Ollama.

Backend:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r backend\dev-requirements.txt
$env:PYTHONPATH = "$PWD\backend"
python backend\entry.py
```

Frontend (second terminal):

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

Desktop shell (third terminal, after starting the UI and backend):

```powershell
npm install
$env:VITE_DEV_SERVER_URL = "http://127.0.0.1:5173"
npm start
```

The UI calls the local API at `http://127.0.0.1:8766`.

## Blender compatibility

JARVIS Blender Studio targets Blender 5.3.1 and requires Blender 5.3.0 or newer. The project includes both a legacy add-on for JARVIS automatic setup and a modern Blender Extension ZIP for manual installation. The legacy method remains supported by Blender 5.3, although Blender recommends Extensions for newly distributed add-ons.

## First Blender connection

1. Install Blender 5.3.1 (minimum supported version: 5.3.0) and run it once.
2. Start JARVIS and open **Blender Studio**.
3. Click **Install Bridge**. JARVIS copies the add-on into the detected Blender user add-ons folder and enables it with Blender's background preferences command.
4. Close and reopen Blender if it was already running.
5. Keep Blender open. The add-on starts a token-authenticated local server on `127.0.0.1:8765`.
6. Return to JARVIS. The bridge indicator should change to **READY**.
7. Enter a prompt and choose **Generate in Blender**.
8. Saved `.blend` / `.fbx` files are written under `Documents/JARVIS/Designs`.

The add-on can be viewed in Blender under **View3D > Sidebar > JARVIS**.

## Build the Windows installer

Run `Build-NEBRAS.cmd` from a Windows x64 developer machine. It builds the Python backend with PyInstaller, builds the frontend and packages the Electron application with NSIS. The expected output is `release/JARVIS-Setup.exe`.

The current execution environment cannot validate the generated installer on a clean Windows machine; do not publish a release until the acceptance checklist in `docs/RELEASE-CHECKLIST.md` has been completed.

## Security model

- The backend binds to loopback only.
- The Blender bridge binds to `127.0.0.1` only and checks a per-user token stored in `%LOCALAPPDATA%\JARVIS\config\blender.token`.
- The AI may propose only a documented list of scene operations. It cannot submit Python source, shell commands or arbitrary file paths.
- File names are reduced to a basename and outputs are confined to the JARVIS Designs folder.
- Camera, microphone, global wake-word and OS automation features are not implemented in this build.

## Project map

- `frontend/` - React + TypeScript UI.
- `electron/` - secure Electron main/preload processes.
- `backend/nebras/` - FastAPI, Ollama, telemetry, memory, Blender services.
- `resources/blender_addon/` - Blender 5.3.0+ legacy add-on used by automatic installation.
- `resources/blender_extension/` - Blender 5.3.0+ Extension package source for manual Install from Disk.
- `.github/workflows/build-windows.yml` - Windows x64 CI build.
- `Build-NEBRAS.cmd` - one-command developer build.
- `docs/` - developer notes and release checklist.
