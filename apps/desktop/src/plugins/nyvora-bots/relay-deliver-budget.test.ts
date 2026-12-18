import { execFileSync } from 'node:child_process'
import { delimiter, join } from 'node:path'

import { describe, expect, it } from 'vitest'

import {
  RELAY_DELIVER_BACKEND_CEILING_MS,
  RELAY_DELIVER_SETTLEMENT_MARGIN_MS,
  RELAY_DELIVER_TIMEOUT_MS,
  RELAY_TURN_ATTEMPT_MS,
  RELAY_TURN_LOCK_WAIT_MS,
  RELAY_TURN_MAX_ATTEMPTS
} from './relay-budget'

// Exercise the Python defaults at runtime. Reading implementation source here
// would test formatting and paths instead of the cross-language contract.
const repoRoot = join(process.cwd(), '..', '..')

function backendBudgets(): {
  turnWaitSeconds: number
  attemptTimeoutSeconds: number
  maxAttempts: number
  settlementMarginSeconds: number
} {
  const script = [
    'import json',
    'from nyvora.cli.config_defaults import DEFAULT_CONFIG',
    'from bots.relay import TURN_ATTEMPT_TIMEOUT_SECONDS, TURN_MAX_ATTEMPTS, DESKTOP_DELIVER_SETTLEMENT_MARGIN_SECONDS',
    'print(json.dumps({',
    '  "turnWaitSeconds": DEFAULT_CONFIG["bot_mode"]["turn_wait_seconds"],',
    '  "attemptTimeoutSeconds": TURN_ATTEMPT_TIMEOUT_SECONDS,',
    '  "maxAttempts": TURN_MAX_ATTEMPTS,',
    '  "settlementMarginSeconds": DESKTOP_DELIVER_SETTLEMENT_MARGIN_SECONDS,',
    '}))'
  ].join('\n')
  const python = process.env.NYVORA_PYTHON || 'python3'
  const inheritedPythonPath = process.env.PYTHONPATH ? `${process.env.PYTHONPATH}${delimiter}` : ''
  const output = execFileSync(python, ['-c', script], {
    cwd: repoRoot,
    encoding: 'utf8',
    env: {
      ...process.env,
      PYTHONPATH: `${join(repoRoot, 'src')}${delimiter}${repoRoot}${delimiter}${inheritedPythonPath}`
    }
  })

  return JSON.parse(output) as ReturnType<typeof backendBudgets>
}

const backend = backendBudgets()

describe('bot_relay.deliver budget mirrors', () => {
  it('mirrors the backend turn-lock default', () => {
    expect(RELAY_TURN_LOCK_WAIT_MS).toBe(backend.turnWaitSeconds * 1000)
  })

  it('mirrors the backend per-attempt turn timeout and attempt ceiling', () => {
    expect(RELAY_TURN_ATTEMPT_MS).toBe(backend.attemptTimeoutSeconds * 1000)
    expect(RELAY_TURN_MAX_ATTEMPTS).toBe(backend.maxAttempts)
  })

  it('shares its settlement margin with the backend waiter budget', () => {
    expect(RELAY_DELIVER_SETTLEMENT_MARGIN_MS).toBe(backend.settlementMarginSeconds * 1000)
  })

  it('keeps the client deadline strictly greater than the backend ceiling', () => {
    expect(RELAY_DELIVER_SETTLEMENT_MARGIN_MS, 'settlement margin must be positive').toBeGreaterThan(0)
    expect(RELAY_DELIVER_BACKEND_CEILING_MS).toBe(
      RELAY_TURN_LOCK_WAIT_MS + RELAY_TURN_ATTEMPT_MS * RELAY_TURN_MAX_ATTEMPTS
    )
    expect(RELAY_DELIVER_TIMEOUT_MS).toBe(RELAY_DELIVER_BACKEND_CEILING_MS + RELAY_DELIVER_SETTLEMENT_MARGIN_MS)
  })
})
