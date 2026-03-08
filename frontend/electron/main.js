/**
 * Electron Main Process - VulnMate
 * Manages app lifecycle, window creation, and Python backend process.
 */
const { app, BrowserWindow, ipcMain, shell, Menu } = require('electron')
const path = require('path')
const { spawn } = require('child_process')
const fs = require('fs')

const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged

let mainWindow = null
let pythonProcess = null

// ── Window Creation ────────────────────────────────────────────────────────

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1600,
    height: 950,
    minWidth: 1200,
    minHeight: 700,
    frame: false,           // Custom titlebar
    titleBarStyle: 'hidden',
    backgroundColor: '#0d1117',
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
      webSecurity: false,   // Allow loading local resources
    },
    icon: isDev
      ? path.join(__dirname, '../src/assets/icon.png')
      : path.join(process.resourcesPath, 'assets', 'icon.png'),
  })

  // Remove default menu
  Menu.setApplicationMenu(null)

  if (isDev) {
    mainWindow.loadURL('http://localhost:5173')
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'))
  }

  mainWindow.on('closed', () => {
    mainWindow = null
  })
}

// ── Python Backend ─────────────────────────────────────────────────────────

function startPythonBackend() {
  let pythonCmd = 'python'
  let backendPath

  if (isDev) {
    backendPath = path.join(__dirname, '../../backend/main.py')
    const venvWin = path.join(__dirname, '../../venv/Scripts/python.exe')
    const venvUnix = path.join(__dirname, '../../venv/bin/python')
    if (fs.existsSync(venvWin)) pythonCmd = venvWin
    else if (fs.existsSync(venvUnix)) pythonCmd = venvUnix
  } else {
    backendPath = path.join(process.resourcesPath, 'backend', 'main.py')
    // Use bundled python in production
    const bundledPython = path.join(process.resourcesPath, 'python', 'python.exe')
    if (fs.existsSync(bundledPython)) {
      pythonCmd = bundledPython
    }
  }

  try {
    pythonProcess = spawn(pythonCmd, [backendPath], {
      cwd: path.dirname(backendPath),
      env: { ...process.env },
    })

    pythonProcess.stdout.on('data', (data) => {
      console.log(`[Python] ${data.toString().trim()}`)
      if (mainWindow) {
        mainWindow.webContents.send('backend:log', data.toString())
      }
    })

    pythonProcess.stderr.on('data', (data) => {
      console.error(`[Python ERR] ${data.toString().trim()}`)
    })

    pythonProcess.on('close', (code) => {
      console.log(`[Python] process exited with code ${code}`)
    })

    console.log('[Electron] Python backend started')
  } catch (err) {
    console.error('[Electron] Failed to start Python backend:', err)
  }
}

// ── App Lifecycle ──────────────────────────────────────────────────────────

app.whenReady().then(() => {
  startPythonBackend()

  // Small delay to let backend start
  setTimeout(createWindow, isDev ? 0 : 2000)

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

app.on('window-all-closed', () => {
  if (pythonProcess) {
    pythonProcess.kill()
  }
  if (process.platform !== 'darwin') {
    app.quit()
  }
})

app.on('before-quit', () => {
  if (pythonProcess) {
    pythonProcess.kill()
  }
})

// ── IPC Handlers ──────────────────────────────────────────────────────────

// Window controls (custom titlebar)
ipcMain.on('window:minimize', () => mainWindow?.minimize())
ipcMain.on('window:maximize', () => {
  if (mainWindow?.isMaximized()) {
    mainWindow.unmaximize()
  } else {
    mainWindow?.maximize()
  }
})
ipcMain.on('window:close', () => mainWindow?.close())

// Open external links in browser
ipcMain.on('shell:open', (_, url) => shell.openExternal(url))

// Backend status check
ipcMain.handle('backend:status', async () => {
  return { running: pythonProcess !== null && !pythonProcess.killed }
})
