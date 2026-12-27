const { app, BrowserWindow, ipcMain, shell } = require('electron');
const path = require('node:path');
const { spawn } = require('node:child_process');
const fs = require('node:fs');

let mainWindow = null;
let backendProcess = null;
const API_HEALTH = 'http://127.0.0.1:8766/api/health';

function startBackend() {
  if (backendProcess && !backendProcess.killed) return;
  const env = { ...process.env, NEBRAS_API_PORT: '8766' };
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, 'backend', 'nebras-backend.exe');
    if (!fs.existsSync(exe)) throw new Error(`NEBRAS backend runtime is missing: ${exe}`);
    backendProcess = spawn(exe, [], { env, windowsHide: true, stdio: 'ignore' });
  } else {
    const root = path.resolve(__dirname, '..');
    const backendDir = path.join(root, 'backend');
    env.PYTHONPATH = backendDir + (env.PYTHONPATH ? path.delimiter + env.PYTHONPATH : '');
    const python = process.env.NEBRAS_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
    backendProcess = spawn(python, ['entry.py'], { cwd: backendDir, env, windowsHide: true, stdio: 'ignore' });
  }
  backendProcess.on('exit', () => { backendProcess = null; });
}

async function waitForBackend(timeoutMs = 25000) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    try {
      const response = await fetch(API_HEALTH, { signal: AbortSignal.timeout(1200) });
      if (response.ok) return true;
    } catch (_) { /* backend may still be starting */ }
    await new Promise((resolve) => setTimeout(resolve, 350));
  }
  return false;
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1500,
    height: 920,
    minWidth: 980,
    minHeight: 660,
    frame: false,
    backgroundColor: '#030b16',
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  mainWindow.once('ready-to-show', () => mainWindow.show());
  mainWindow.on('closed', () => { mainWindow = null; });

  if (!app.isPackaged && process.env.VITE_DEV_SERVER_URL) {
    mainWindow.loadURL(process.env.VITE_DEV_SERVER_URL);
  } else if (!app.isPackaged) {
    mainWindow.loadURL('http://127.0.0.1:5173');
  } else {
    mainWindow.loadFile(path.join(app.getAppPath(), 'frontend', 'dist', 'index.html'));
  }
}

ipcMain.handle('window:minimize', () => mainWindow?.minimize());
ipcMain.handle('window:toggle-maximize', () => {
  if (!mainWindow) return false;
  if (mainWindow.isMaximized()) mainWindow.unmaximize(); else mainWindow.maximize();
  return mainWindow.isMaximized();
});
ipcMain.handle('window:close', () => mainWindow?.close());
ipcMain.handle('app:open-external', async (_event, url) => {
  if (typeof url === 'string' && /^https:\/\//i.test(url)) await shell.openExternal(url);
});

app.whenReady().then(async () => {
  app.setAppUserModelId('com.clicklytics.nebras');
  try {
    startBackend();
    const ready = await waitForBackend();
    createWindow();
    if (!ready) {
      mainWindow?.webContents.once('did-finish-load', () => {
        mainWindow?.webContents.executeJavaScript("window.dispatchEvent(new CustomEvent('nebras-backend-error'))");
      });
    }
  } catch (error) {
    createWindow();
    mainWindow?.webContents.once('did-finish-load', () => {
      mainWindow?.webContents.executeJavaScript(`window.dispatchEvent(new CustomEvent('nebras-backend-error', {detail: ${JSON.stringify(String(error))}}))`);
    });
  }
});

app.on('before-quit', () => {
  if (backendProcess && !backendProcess.killed) {
    try { backendProcess.kill(); } catch (_) { /* best-effort shutdown */ }
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});
