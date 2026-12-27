# Windows Release Acceptance Checklist

Do not label a public build production-ready until each applicable row is verified on a clean Windows 10 and Windows 11 x64 machine.

| Check | Status in current authoring run | Evidence required before release |
|---|---|---|
| Python backend syntax check | Pending | `compileall` output |
| Backend unit tests | Pending | pytest output |
| Frontend TypeScript build | Not run here | `npm --prefix frontend run build` |
| Blender 5.3.1 add-on enable | Not tested here | Blender 5.3.1 console + Preferences |
| Blender 5.3.1 Extension ZIP install | Not tested here | Preferences > Get Extensions > Install from Disk |
| Blender bridge auth | Not tested here | authenticated `/health` request |
| Blender create primitive | Not tested here | saved .blend scene |
| Blender save file | Not tested here | open saved `.blend` after Blender restart |
| Ollama chat | Not tested here | local response log |
| Ollama scene plan | Not tested here | recipe captured and reviewed |
| PyInstaller one-file runtime | Not run here | packaged backend starts on clean host |
| NSIS installer | Not run here | `NEBRAS-Setup.exe` created on Windows |
| Install/uninstall | Not tested here | Windows Apps list + uninstaller result |
| Upgrade preserves memories | Not tested here | before/after SQLite hash or row count |
| No Python/Node required for end user | Not tested here | clean VM test |
| Antivirus and signing review | Not tested here | signed release + reputation scan |

## Release blockers

- Ollama, Blender, model download provisioning and voice packages are not bundled.
- Wake-word detection, STT, TTS, camera hand tracking, weather, media controls, reminders and full OS automation are not part of this build.
- The Blender creator currently builds blockouts and simple scenes, not final production character assets.
