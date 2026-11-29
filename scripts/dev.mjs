import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const root = process.cwd();
const vite = resolve(root, 'node_modules/vite/bin/vite.js');
const viteConfig = resolve(root, 'frontend/vite.config.ts');
if (!existsSync(vite)) {
  console.error('Frontend packages are missing. Run npm install first.');
  process.exit(1);
}

const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const children = [
  spawn(python, ['-m', 'uvicorn', 'app.main:app', '--app-dir', 'backend', '--host', '127.0.0.1', '--port', process.env.PORT || '3001'], { cwd: root, stdio: 'inherit' }),
  spawn(process.execPath, [vite, '--config', viteConfig, '--host', '127.0.0.1', '--port', '5173', '--strictPort'], { cwd: root, stdio: 'inherit' }),
];

let stopping = false;
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  for (const child of children) if (child.exitCode === null) child.kill();
  process.exitCode = code;
}

for (const child of children) {
  child.on('error', (error) => {
    console.error(`Could not start ${child.spawnargs[0]}: ${error.message}`);
    stop(1);
  });
  child.on('exit', (code) => {
    if (!stopping) stop(code || 0);
  });
}

process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));
