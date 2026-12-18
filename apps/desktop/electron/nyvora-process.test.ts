import { describe, expect, it } from 'vitest'

import { commandLineIsNyvoraRuntime } from './nyvora-process'

// HX003: process identity comes from a whole argv TOKEN, never an argv substring.
describe('commandLineIsNyvoraRuntime (HX003 token matching)', () => {
  it('matches a real NYVORA gateway command line', () => {
    expect(commandLineIsNyvoraRuntime('nyvora\0gateway\0run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('nyvora gateway run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('nyvora --profile work gateway run')).toBe(true)
  })

  it('matches a NYVORA launched by an interpreter (basename of a path token)', () => {
    expect(commandLineIsNyvoraRuntime('/venv/bin/python\0/venv/bin/nyvora\0gateway\0run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('C:\\NYVORA\\nyvora.exe gateway run')).toBe(true)
  })

  // The bug this replaces: a bare `.includes('nyvora')` matched any of these.
  it('does NOT match an unrelated process whose path merely contains "nyvora"', () => {
    expect(commandLineIsNyvoraRuntime('vim /home/user/nyvora-notes.txt')).toBe(false)
    expect(commandLineIsNyvoraRuntime('/opt/nyvorabrew/bin/tool --run')).toBe(false)
    expect(commandLineIsNyvoraRuntime('node /srv/nyvora-dashboard/server.js')).toBe(false)
    expect(commandLineIsNyvoraRuntime('cat ~/.nyvora/config.yaml')).toBe(false)
  })

  // G2 (#150283): the real unmanaged-gateway launch is `python -m nyvora.cli.main … gateway
  // run`, which the executable-basename-only matcher REJECTED — so findRunningGatewayProfiles
  // missed a live gateway at first launch / profile repair. Mirror the canonical Python matcher
  // (gateway.status.looks_like_gateway_command_line): recognize the module entry point, by argv
  // TOKENS not a substring, carrying the gateway subcommand.
  it('matches a module-launched gateway (python -m nyvora.cli.main … gateway run)', () => {
    expect(commandLineIsNyvoraRuntime('python\0-m\0nyvora.cli.main\0-p\0x\0gateway\0run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('python -m nyvora.cli.main -p x gateway run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('/venv/bin/python /venv/lib/nyvora.cli/main.py gateway run')).toBe(true)
    expect(commandLineIsNyvoraRuntime('python -m nyvora.cli.main --profile work gateway run')).toBe(true)
  })

  it('does NOT match a module entry without the gateway subcommand, nor an unrelated nyvora-tool path', () => {
    // A nyvora.cli.main invocation that is not a gateway (e.g. `chat`) is not a running gateway.
    expect(commandLineIsNyvoraRuntime('python -m nyvora.cli.main chat')).toBe(false)
    // HX003: no substring; an unrelated tool whose path contains "nyvora" is never a runtime.
    expect(commandLineIsNyvoraRuntime('/opt/nyvora-tool/foo gateway run')).toBe(false)
    // `-p gateway` is a profile value, not a subcommand.
    expect(commandLineIsNyvoraRuntime('python -m nyvora.cli.main -p gateway chat')).toBe(false)
  })
})
