# J.A.R.V.I.S. 2.0 - Test Report

**Test date:** 2026-12-23  
**Environment:** Linux authoring container, Python 3.13.5, Node 22.16.0; not a Windows 10/11 test host. Frontend manifest pins Vite 8.4.5 / React 19.3.1; these dependencies could not be installed in this run.

| Test | Result | Evidence / note |
|---|---|---|
| Backend Python syntax (`compileall`) | PASS | `python -m compileall -q backend` completed without errors. |
| Blender recipe unit tests | PASS | 14 tests passed: allow-list, unsafe op rejection, primitive validation, safe path basename, clear-scene guard, operation cap, offline room template, default-save behaviour and explicit no-save behaviour. |
| FastAPI health endpoint | PASS | TestClient `GET /api/health` returned HTTP 200. |
| Backend route smoke checks | PASS | Time, AI status, Blender status and activity endpoints returned HTTP 200; design request without a connected Blender bridge returned the expected HTTP 409. |
| System vitals endpoint | PASS | TestClient `GET /api/system/vitals` returned HTTP 200. Battery API absence was handled as unavailable. |
| SQLite memory create/search/delete | PASS | TestClient POST, GET search and DELETE all returned HTTP 200. |
| PDF user guide render | PASS | 3 pages rendered to PNG and visually inspected. |
| Frontend npm install / TypeScript build | NOT TESTED | `npm install` in `frontend/` exceeded the available execution window; no successful Vite/TypeScript build is claimed. |
| Electron startup | NOT TESTED | Electron dependencies were not installed in this environment. |
| Blender add-on enable / bridge execution | NOT TESTED | Blender is not installed in this environment. |
| Ollama model inference | NOT TESTED | No local Ollama daemon/model was available. |
| PyInstaller standalone backend | NOT TESTED | Windows x64 packaging was not run. |
| NSIS Windows installer | NOT TESTED | Must be built on Windows CI or a Windows developer machine. |
| Clean Windows 10/11 installation and reboot | NOT TESTED | Requires a clean Windows test VM/device. |

| Blender 5.3.1 compatibility metadata | PASS | Static checks confirm add-on minimum (5, 3, 0), Extension manifest minimum 5.3.0, and backend installer version gate. This does not replace an in-Blender runtime test. |
| Blender 5.3.1 runtime execution | NOT TESTED | Blender executable is not installed in this authoring environment. |

## Release blockers

- Build the Windows x64 installer and test it on clean Windows 10/11 systems.
- Verify the Blender bridge and Extension ZIP inside Blender 5.3.1 on Windows.
- Verify Ollama chat and scene planning using the intended Qwen model.
- Voice, wake-word, STT, TTS, hand tracking, weather, reminder notifications, media controls and broad OS automation are not implemented.
- The Blender creator currently builds scene blockouts and simple scenes; it does not yet generate finished characters or VRChat-ready avatars.
