import { defineConfig } from '@playwright/test'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'

const localPython = process.platform === 'win32'
  ? ['../.tooling/runtime/Scripts/python.exe','../.venv/Scripts/python.exe']
  : ['../.venv/bin/python']
const python = localPython.find(existsSync) ?? 'python'
const hostBrowser = process.env.MEDISHARE_BROWSER_PATH
const backendCommand = python === 'python' ? python : `"${resolve(python)}"`
export default defineConfig({
  testDir: 'tests',
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:5174',
    viewport: { width: 1440, height: 900 },
    launchOptions: hostBrowser ? {executablePath:hostBrowser} : undefined,
    trace: 'retain-on-failure',
  },
  webServer: [
    {command: `${backendCommand} -m app.e2e_server`, cwd: '../backend', url: 'http://localhost:8001/ready',
      reuseExistingServer:false, timeout:60_000},
    {command: 'npm run dev -- --port 5174', env:{MEDISHARE_API_URL:'http://localhost:8001'}, url:'http://localhost:5174',
      reuseExistingServer:false, timeout:60_000},
  ],
})
