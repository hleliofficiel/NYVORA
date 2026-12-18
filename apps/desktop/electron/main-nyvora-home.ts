// The NYVORA home the desktop main process runs against, resolved once at boot.
// Resolving it here also registers it with the file-preview read guard, so the
// home's (and every profile's) credential stores are refused before any IPC
// read can be served.

import { resolveDesktopNYVORAHome } from './data-paths'
import { directoryExists } from './fs-probes'
import { setSensitiveNyvoraHome } from './hardening'
import { readWindowsUserEnvVar } from './windows-user-env'

export function resolveMainNyvoraHome(home: string): string {
  const nyvoraHome = resolveDesktopNYVORAHome({
    home,
    directoryExists,
    readWindowsHome: (): string | null => readWindowsUserEnvVar('NYVORA_HOME')
  })

  setSensitiveNyvoraHome(nyvoraHome)

  return nyvoraHome
}
