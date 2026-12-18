/**
 * NYVORA_PYTHON for the electron contracts that drive real nyvora.cli / pm code
 * (mac-sign, source-backend, checkout-source). CI exports the PM test
 * environment's interpreter; a developer's plain `pnpm exec vitest` does not, and the
 * PATH python3 lacks the application dependencies. Resolve the checkout's test
 * interpreter the way scripts/run_tests.sh does. Workers inherit process.env.
 *
 * NYVORA local note: when the checkout already has a working `.venv`, prefer it
 * immediately. The full `run-in-nyvora-env` path re-syncs the environment via
 * setup-nyvora.sh whenever activation stamps go stale, which can hang for
 * minutes (observed: killed at 240s) on a machine whose `.venv` is already
 * complete. The slow path remains the fallback when no usable `.venv` exists.
 */
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

const repo = path.resolve(import.meta.dirname, '../..')

function usableVenvPython(): string | null {
  const candidates =
    process.platform === 'win32'
      ? [path.join(repo, '.venv', 'Scripts', 'python.exe'), path.join(repo, 'venv', 'Scripts', 'python.exe')]
      : [path.join(repo, '.venv', 'bin', 'python'), path.join(repo, 'venv', 'bin', 'python')]
  for (const candidate of candidates) {
    try {
      const st = fs.statSync(candidate)
      if (!st.isFile()) {
        continue
      }
      // Prove it can import a stdlib module before trusting it (cheap, ~50ms).
      execFileSync(candidate, ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8', stdio: 'pipe' })
      return candidate
    } catch {
      // try the next candidate
    }
  }

  return null
}

export default function setup(): void {
  if (process.env.NYVORA_PYTHON || process.platform === 'win32') {
    return
  }

  const local = usableVenvPython()
  if (local) {
    process.env.NYVORA_PYTHON = local

    return
  }

  try {
    const python = execFileSync(
      'bash',
      [path.join(repo, 'scripts', 'run-in-nyvora-env'), 'sh', '-c', 'printf %s "$__NYVORA_TEST_PYTHON"'],
      { cwd: repo, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], timeout: 120_000 }
    )

    if (python) {
      process.env.NYVORA_PYTHON = python
    }
  } catch (error: unknown) {
    // Electron tests that need no Python still run; only the contracts above fail, naming NYVORA_PYTHON.
    console.warn(`vitest: could not resolve the NYVORA test interpreter: ${String(error)}`)
  }
}
