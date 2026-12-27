@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo ==========================================
echo   J.A.R.V.I.S. - Windows x64 Release Build
echo ==========================================

where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python Launcher not found. Install Python 3.11 x64 to build from source.
  exit /b 1
)
py -3.11 --version >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python 3.11 was not found. Install Python 3.11 x64.
  exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
  echo ERROR: Node.js not found. Install Node.js 24 x64 to build from source.
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo ERROR: npm not found.
  exit /b 1
)

if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 exit /b 1
python -m pip install -r backend\dev-requirements.txt
if errorlevel 1 exit /b 1

echo [1/5] Packaging standalone backend...
pushd backend
pyinstaller --noconfirm --clean --onefile --noconsole --name nebras-backend --distpath dist --workpath build --hidden-import nebras.main --collect-all fastapi --collect-all uvicorn --collect-all httpx --collect-all psutil --collect-all pydantic --add-data "..\resources\blender_addon;resources\blender_addon" entry.py
if errorlevel 1 (popd & exit /b 1)
popd

echo [2/5] Installing desktop dependencies...
npm install
if errorlevel 1 exit /b 1
npm --prefix frontend install
if errorlevel 1 exit /b 1

echo [3/5] Building production frontend...
npm --prefix frontend run build
if errorlevel 1 exit /b 1

echo [4/5] Building Windows installer...
npx electron-builder --win nsis --x64
if errorlevel 1 exit /b 1

echo [5/5] Verifying release artifact...
if not exist release\NEBRAS-Setup.exe (
  echo ERROR: Installer output was not found.
  exit /b 1
)
certutil -hashfile release\NEBRAS-Setup.exe SHA256

echo.
echo BUILD COMPLETE: release\NEBRAS-Setup.exe
echo Note: test the installer on a clean Windows 10/11 x64 machine before public release.
exit /b 0
