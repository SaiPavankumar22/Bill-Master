import { spawn } from 'node:child_process';

const root = process.cwd();
const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const port = process.env.PORT || '8000';
const server = spawn(
  python,
  ['-m', 'uvicorn', 'app.main:app', '--app-dir', 'backend', '--host', '0.0.0.0', '--port', port],
  { cwd: root, stdio: 'inherit' },
);

let stopping = false;
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  if (server.exitCode === null) server.kill();
  process.exitCode = code;
}

server.on('error', (error) => {
  console.error(`Could not start ${python}: ${error.message}`);
  stop(1);
});
server.on('exit', (code) => stop(code || 0));
process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));
