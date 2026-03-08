/**
 * Electron Preload Script
 * Exposes a safe, curated window.api object to the renderer
 * via contextBridge (no direct Node.js access in renderer).
 */
const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('api', {
  // Window controls
  minimize: () => ipcRenderer.send('window:minimize'),
  maximize: () => ipcRenderer.send('window:maximize'),
  close: () => ipcRenderer.send('window:close'),

  // Backend management
  getBackendStatus: () => ipcRenderer.invoke('backend:status'),
  onBackendLog: (callback) => ipcRenderer.on('backend:log', (_, data) => callback(data)),

  // External links
  openExternal: (url) => ipcRenderer.send('shell:open', url),

  // Platform info
  platform: process.platform,
})
