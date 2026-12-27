const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('nebrasDesktop', {
  minimize: () => ipcRenderer.invoke('window:minimize'),
  toggleMaximize: () => ipcRenderer.invoke('window:toggle-maximize'),
  close: () => ipcRenderer.invoke('window:close'),
  openExternal: (url) => ipcRenderer.invoke('app:open-external', url),
});
