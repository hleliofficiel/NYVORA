import { contextBridge, ipcRenderer, webFrame, webUtils } from 'electron'

import { unwrapCloudSignInIpc } from '../../shared/src/cloud-signin-ipc'

import type { DesktopDefaultProfileChange, DesktopProfileRoute } from './desktop-profile'
import type { GatewayServiceBridge, GatewayServiceStatus } from './gateway-service-types'
import type { HudModifierApi, HudModifierStatus } from './hud-modifier-types'
import { customWindowControlsEnabled } from './window-controls'

// Which translucency the OS can back. Asked synchronously because the renderer
// needs it before its first paint, and answered by main because deciding it
// needs `os.release()` — a sandboxed preload may only require electron, events,
// timers and url, so importing node:os here throws before contextBridge runs
// and takes the ENTIRE bridge down with it (window.nyvoraDesktop undefined =>
// "Desktop IPC bridge is unavailable"). No reply means no glass, which degrades
// to an ordinary opaque window rather than a page thinned over nothing.
const translucencySupport = ipcRenderer.sendSync('nyvora:translucency:support')
const hudWindowing = ipcRenderer.sendSync('nyvora:hud:windowing')
const hudNativeDrag = hudWindowing?.nativeDrag === true

const launchFlags: { localModels?: boolean; assumeFreshInstall?: boolean; launchId?: string } | undefined =
  ipcRenderer.sendSync('nyvora:feature-flags')

// Local, sanitized skin payload for the first renderer theme paint. This does
// not wait on `gateway.ready`, so an unreachable remote primary cannot force
// the built-in palette over the skin configured on this machine.
const localSkin = ipcRenderer.sendSync('nyvora:skin:local')

// This machine's UI preferences store (#145213), read before the first paint so
// a preference set in another window or in this machine's Webapp paints at once.
const uiPreferencesSnapshot = ipcRenderer.sendSync('nyvora:ui-preferences:snapshot')

contextBridge.exposeInMainWorld('nyvoraDesktop', {
  glassSupported: translucencySupport?.glass === true,
  translucencySupported: translucencySupport?.translucency === true,
  // Launch-flag fact: the app was started with --local, so the renderer may
  // show the local-models surfaces. Static for the window's lifetime.
  localModelsEnabled: launchFlags?.localModels === true,
  // Dev-only launch fact: an unpackaged app started with --fresh-install, so
  // onboarding treats this launch as a fresh install. Always false when packaged.
  assumeFreshInstall: launchFlags?.assumeFreshInstall === true,
  // This app launch's id: the same in every window until the app quits.
  launchId: typeof launchFlags?.launchId === 'string' ? launchFlags.launchId : undefined,
  localSkin: localSkin && typeof localSkin === 'object' ? localSkin : null,
  uiPreferences: {
    snapshot: uiPreferencesSnapshot && typeof uiPreferencesSnapshot === 'object' ? uiPreferencesSnapshot : null,
    read: () => ipcRenderer.invoke('nyvora:ui-preferences:read'),
    write: payload => ipcRenderer.invoke('nyvora:ui-preferences:write', payload),
    onChanged: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('nyvora:ui-preferences:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:ui-preferences:changed', listener)
    }
  },
  getConnection: (profile, opts) => ipcRenderer.invoke('nyvora:connection', profile, opts).then(unwrapCloudSignInIpc),
  // Loopback origin that hosts YouTube's player for the file:// renderer.
  getEmbedHostOrigin: () => ipcRenderer.invoke('nyvora:embed-host:origin'),
  // Registry-scoped backend resolution: { connectionId, profile } → descriptor.
  getConnectionFor: payload => ipcRenderer.invoke('nyvora:connection:for', payload).then(unwrapCloudSignInIpc),
  getProfileRoutes: profiles => ipcRenderer.invoke('nyvora:plugin-profile-routes', profiles),
  revalidateConnection: (opts?: { connectionId?: null | string; force?: boolean; primary?: boolean }) =>
    ipcRenderer.invoke('nyvora:connection:revalidate', opts),
  getGatewayWsUrl: (profile, options) =>
    ipcRenderer
      .invoke('nyvora:gateway:ws-url', profile, options?.wake ? { wake: true } : undefined)
      .then(unwrapCloudSignInIpc),
  // Registry-scoped fresh WS URL: { connectionId, profile } → result shape of
  // getGatewayWsUrl, minted against that connection's backend.
  getGatewayWsUrlFor: payload => ipcRenderer.invoke('nyvora:gateway:ws-url-for', payload).then(unwrapCloudSignInIpc),
  // { connectionId, profile, pluginId, path } → one-use local plugin socket URL, null, or { refused: 'permission' }.
  getPluginWsUrl: payload => ipcRenderer.invoke('nyvora:plugin:ws-url', payload),
  // Union agent roster across every registered connection.
  getAgentRoster: () => ipcRenderer.invoke('nyvora:agents:roster'),
  openSessionWindow: (sessionId, opts) => ipcRenderer.invoke('nyvora:window:openSession', sessionId, opts),
  openSessionInTerminal: (sessionId, opts) => ipcRenderer.invoke('nyvora:window:openInTerminal', sessionId, opts),
  openWindow: (options?: DesktopProfileRoute) => ipcRenderer.invoke('nyvora:window:openInstance', options),
  openBrowserWindow: tabId => ipcRenderer.invoke('nyvora:window:openBrowser', tabId),
  windowRelay: {
    send: payload => ipcRenderer.send('nyvora:window:relay', payload),
    onMessage: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:window:relay', listener)

      return () => ipcRenderer.removeListener('nyvora:window:relay', listener)
    }
  },
  onBrowserPopoutClosed: callback => {
    const listener = (_event, tabId) => callback(tabId)
    ipcRenderer.on('nyvora:browser-popout:closed', listener)

    return () => ipcRenderer.removeListener('nyvora:browser-popout:closed', listener)
  },
  claimAmbientCue: key => ipcRenderer.invoke('nyvora:ambient:claim', key),
  windowControls: {
    custom: customWindowControlsEnabled(),
    minimize: () => ipcRenderer.send('nyvora:window-control', 'minimize'),
    toggleMaximize: () => ipcRenderer.send('nyvora:window-control', 'toggle-maximize'),
    close: () => ipcRenderer.send('nyvora:window-control', 'close')
  },
  wakeIndicator: {
    getState: () => ipcRenderer.invoke('nyvora:wake-indicator:get'),
    setState: state => ipcRenderer.send('nyvora:wake-indicator:set', state),
    onState: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nyvora:wake-indicator:state', listener)

      return () => ipcRenderer.removeListener('nyvora:wake-indicator:state', listener)
    }
  },
  chatOnboarding: {
    size: mode => ipcRenderer.send('nyvora:window:size', mode)
  },
  petOverlay: {
    // Main renderer → main process: window lifecycle + drag. `request` is
    // `{ bounds, screen }`; resolves with the screen bounds it actually used.
    open: request => ipcRenderer.invoke('nyvora:pet-overlay:open', request),
    close: () => ipcRenderer.invoke('nyvora:pet-overlay:close'),
    setBounds: bounds => ipcRenderer.send('nyvora:pet-overlay:set-bounds', bounds),
    setIgnoreMouse: ignore => ipcRenderer.send('nyvora:pet-overlay:ignore-mouse', ignore),
    // Flip the overlay focusable (and focus it) while the composer needs keys.
    setFocusable: focusable => ipcRenderer.send('nyvora:pet-overlay:set-focusable', focusable),
    // Main renderer → overlay (forwarded by main): push the latest pet state.
    pushState: payload => ipcRenderer.send('nyvora:pet-overlay:state', payload),
    // Overlay → main renderer (forwarded by main): pop back in / composer submit.
    control: payload => ipcRenderer.send('nyvora:pet-overlay:control', payload),
    // Overlay subscribes to state pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:pet-overlay:state', listener)

      return () => ipcRenderer.removeListener('nyvora:pet-overlay:state', listener)
    },
    // Main renderer subscribes to overlay control messages.
    onControl: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:pet-overlay:control', listener)

      return () => ipcRenderer.removeListener('nyvora:pet-overlay:control', listener)
    }
  },
  // HUD mode: the chrome-free floating chat. A full app renderer (own gateway)
  // sized as a floating bar, so it mounts the real composer. Main owns the
  // window; `onChanged` keeps every window's toggle truthful.
  hud: {
    nativeDrag: hudNativeDrag,
    windowing: {
      clientPlacement: hudWindowing?.clientPlacement !== false,
      controlDrag: hudWindowing?.controlDrag === true,
      nativeDrag: hudNativeDrag,
      solid: hudWindowing?.solid === true,
      workspaceTransfer: hudWindowing?.workspaceTransfer === true
    },
    open: request => ipcRenderer.invoke('nyvora:hud:open', request),
    close: () => ipcRenderer.invoke('nyvora:hud:close'),
    setIgnoreMouse: ignore => ipcRenderer.send('nyvora:hud:ignore-mouse', ignore),
    beginMove: () => ipcRenderer.send('nyvora:hud:begin-move'),
    endMove: () => ipcRenderer.send('nyvora:hud:end-move'),
    moveBy: delta => ipcRenderer.send('nyvora:hud:move-by', delta),
    setWorkspaceTransfer: transferring => ipcRenderer.send('nyvora:hud:workspace-transfer', transferring),
    setBounds: bounds => ipcRenderer.send('nyvora:hud:set-bounds', bounds),
    resetLayout: () => ipcRenderer.invoke('nyvora:hud:reset-layout'),
    // Whether the band covers the window below the bar. Main pairs it with the
    // user's translucency setting to decide the native frost (macOS vibrancy /
    // Windows 11 DWM backdrop) — see hudFrostFor.
    setFrost: showing => ipcRenderer.invoke('nyvora:hud:frost', showing),
    // The HUD tells main which session it is on; main hands that back to the
    // app window when the HUD closes, so the app can re-home onto it.
    setSession: sessionId => ipcRenderer.send('nyvora:hud:session', sessionId),
    onGoto: callback => {
      const listener = (_event, sessionId) => callback(sessionId)
      ipcRenderer.on('nyvora:hud:goto', listener)

      return () => ipcRenderer.removeListener('nyvora:hud:goto', listener)
    },
    onChanged: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nyvora:hud:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:hud:changed', listener)
    },
    // Linux only, and silent elsewhere: where the cursor is, in page
    // coordinates, or null when it has left the window. Stands in for the
    // mousemove that `setIgnoreMouseEvents(true, { forward: true })` delivers on
    // macOS and Windows but not here.
    onCursor: callback => {
      const listener = (_event, point) => callback(point)
      ipcRenderer.on('nyvora:hud:cursor', listener)

      return () => ipcRenderer.removeListener('nyvora:hud:cursor', listener)
    },
    // Main's game-overlay watch: whether a fullscreen app (a game) is under
    // the HUD, so the renderer can step back to the low-opacity overlay
    // treatment while one owns the screen.
    onGameOverlay: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nyvora:hud:game-overlay', listener)

      return () => ipcRenderer.removeListener('nyvora:hud:game-overlay', listener)
    }
  },
  hudModifier: {
    getSettings: () => ipcRenderer.invoke('nyvora:hud-modifier:settings:get'),
    setEnabled: enabled => ipcRenderer.invoke('nyvora:hud-modifier:settings:set', enabled),
    openPermissionSettings: () => ipcRenderer.invoke('nyvora:hud-modifier:permission'),
    onStatus: callback => {
      const listener = (_event: Electron.IpcRendererEvent, status: HudModifierStatus) => callback(status)
      ipcRenderer.on('nyvora:hud-modifier:status', listener)

      return () => ipcRenderer.removeListener('nyvora:hud-modifier:status', listener)
    }
  } satisfies HudModifierApi,
  // macOS native screenshot gesture; captures require a main-issued request.
  screenshot:
    process.platform === 'darwin'
      ? {
          getSettings: () => ipcRenderer.invoke('nyvora:screenshot:settings:get'),
          setEnabled: enabled => ipcRenderer.invoke('nyvora:screenshot:settings:set', enabled),
          openPermissionSettings: kind => ipcRenderer.invoke('nyvora:screenshot:permission', kind),
          capture: requestId => ipcRenderer.invoke('nyvora:screenshot:capture', requestId),
          onStatus: callback => {
            const listener = (_event, status) => callback(status)
            ipcRenderer.on('nyvora:screenshot:status', listener)

            return () => ipcRenderer.removeListener('nyvora:screenshot:status', listener)
          },
          onRequest: callback => {
            const channel = 'nyvora:screenshot:request'
            const listener = (_event, requestId) => callback(requestId)

            if (ipcRenderer.listenerCount(channel) === 0) {
              ipcRenderer.send('nyvora:screenshot:subscribe', true)
            }

            ipcRenderer.on(channel, listener)

            return () => {
              ipcRenderer.removeListener(channel, listener)

              if (ipcRenderer.listenerCount(channel) === 0) {
                ipcRenderer.send('nyvora:screenshot:subscribe', false)
              }
            }
          }
        }
      : undefined,
  // Quick Entry: the global-hotkey mini composer window. Main owns the OS
  // shortcut + the persisted preference; the quick window only captures text
  // and hands it back, and the primary renderer submits it through the normal
  // prompt path.
  quickEntry: {
    getSettings: () => ipcRenderer.invoke('nyvora:quick-entry:settings:get'),
    setSettings: patch => ipcRenderer.invoke('nyvora:quick-entry:settings:set', patch),
    // Invoke returns the delivery result so the draft is not lost (#85590).
    submit: payload => ipcRenderer.invoke('nyvora:quick-entry:submit', payload),
    // Main cannot invoke the primary renderer, so it receives this ack (#85590).
    ackSubmit: (correlationId, result) => ipcRenderer.send('nyvora:quick-entry:ack', { correlationId, result }),
    dismiss: () => ipcRenderer.send('nyvora:quick-entry:dismiss'),
    // Primary renderer → main → quick window: gateway connection state + the
    // recent-session options the target picker offers. Main caches the latest
    // payload so a freshly spawned quick window starts from truth.
    pushState: payload => ipcRenderer.send('nyvora:quick-entry:state', payload),
    // Quick window subscribes to those pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:quick-entry:state', listener)

      return () => ipcRenderer.removeListener('nyvora:quick-entry:state', listener)
    },
    // Main → primary renderer: a submit captured by the quick window.
    onSubmit: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:quick-entry:submit', listener)

      return () => ipcRenderer.removeListener('nyvora:quick-entry:submit', listener)
    },
    // Main → quick window: you were just summoned (reset draft + refocus).
    onShown: callback => {
      const listener = () => callback()
      ipcRenderer.on('nyvora:quick-entry:shown', listener)

      return () => ipcRenderer.removeListener('nyvora:quick-entry:shown', listener)
    },
    // Main → quick window: the outcome of a submit whose relay already timed
    // out. Delivery is now KNOWN — reconcile the unknown state instead of
    // leaving the user to resend a prompt that may already be delivered.
    onLateResult: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:quick-entry:late-result', listener)

      return () => ipcRenderer.removeListener('nyvora:quick-entry:late-result', listener)
    }
  },
  getBootProgress: () => ipcRenderer.invoke('nyvora:boot-progress:get'),
  getConnectionConfig: profile => ipcRenderer.invoke('nyvora:connection-config:get', profile),
  saveConnectionConfig: payload => ipcRenderer.invoke('nyvora:connection-config:save', payload),
  applyConnectionConfig: payload => ipcRenderer.invoke('nyvora:connection-config:apply', payload),
  testConnectionConfig: payload => ipcRenderer.invoke('nyvora:connection-config:test', payload),
  // Plugin SDK host.setProfileBackend / clearProfileBackend: main confirms
  // natively before a plugin's backend serves, or stops serving, a profile.
  setProfileBackend: payload => ipcRenderer.invoke('nyvora:profile-backend:set', payload),
  confirmSetProfileBackend: payload => ipcRenderer.invoke('nyvora:profile-backend:confirm-set', payload),
  clearProfileBackend: payload => ipcRenderer.invoke('nyvora:profile-backend:clear', payload),
  confirmClearProfileBackend: payload => ipcRenderer.invoke('nyvora:profile-backend:confirm-clear', payload),
  // Opt-in OS-keychain encryption for stored gateway secrets (default off —
  // see secret-storage-policy.ts). get never touches the OS keychain.
  getSecretStorageEncryption: () => ipcRenderer.invoke('nyvora:secret-storage:get'),
  setSecretStorageEncryption: (on: boolean) => ipcRenderer.invoke('nyvora:secret-storage:set', on),
  // v2 multi-connection registry: named agent sources (local / remote / cloud / ssh).
  connections: {
    list: () => ipcRenderer.invoke('nyvora:connections:list'),
    save: payload => ipcRenderer.invoke('nyvora:connections:save', payload),
    remove: id => ipcRenderer.invoke('nyvora:connections:remove', id),
    setPrimary: id => ipcRenderer.invoke('nyvora:connections:set-primary', id),
    setLaunchMode: mode => ipcRenderer.invoke('nyvora:connections:set-launch-mode', mode),
    setLastUsed: id => ipcRenderer.invoke('nyvora:connections:set-last-used', id),
    test: id => ipcRenderer.invoke('nyvora:connections:test', id),
    updateManaged: id => ipcRenderer.invoke('nyvora:connections:update-managed', id),
    // Fan out `nyvora update` to every eligible registered connection.
    // Optional excludeIds skips rows the caller updates through another path.
    updateAll: options => ipcRenderer.invoke('nyvora:connections:update-all', options),
    // Registry lifecycle push (main → renderer): a connection was removed or
    // materially edited, so secondaries scoped to it must be disposed (and,
    // for edits, re-dialed at the new target).
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:connections:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:connections:changed', listener)
    }
  },
  sshConfigHosts: () => ipcRenderer.invoke('nyvora:ssh-config:hosts'),
  sshResolveHost: host => ipcRenderer.invoke('nyvora:ssh-config:resolve', host),
  probeConnectionConfig: remoteUrl => ipcRenderer.invoke('nyvora:connection-config:probe', remoteUrl),
  // `options` lets a registry-editor draft sign in BEFORE it is saved: the
  // main process settles the draft's connection id up front so the login
  // window writes into the per-connection cookie jar the saved entry will
  // read (not the legacy shared jar an unsaved URL would fall back to).
  oauthLoginConnectionConfig: (remoteUrl, options) =>
    ipcRenderer.invoke('nyvora:connection-config:oauth-login', remoteUrl, options),
  oauthLogoutConnectionConfig: remoteUrl => ipcRenderer.invoke('nyvora:connection-config:oauth-logout', remoteUrl),
  // NYVORA Cloud: one system-browser sign-in powers discovery + silent
  // per-agent sign-in (portal token exchange).
  cloud: {
    status: () => ipcRenderer.invoke('nyvora:cloud:status'),
    login: () => ipcRenderer.invoke('nyvora:cloud:login'),
    cancelLogin: () => ipcRenderer.invoke('nyvora:cloud:login-cancel'),
    loginUrl: () => ipcRenderer.invoke('nyvora:cloud:login-url'),
    logout: () => ipcRenderer.invoke('nyvora:cloud:logout'),
    discover: () => ipcRenderer.invoke('nyvora:cloud:discover'),
    agentSignIn: (dashboardUrl, agentId) => ipcRenderer.invoke('nyvora:cloud:agent-sign-in', dashboardUrl, agentId)
  },
  profile: {
    getDefault: () => ipcRenderer.invoke('nyvora:profile:default:get'),
    setDefault: (route: DesktopProfileRoute) => ipcRenderer.invoke('nyvora:profile:default:set', route),
    onDefaultChanged: (callback: (route: DesktopProfileRoute | null, change?: DesktopDefaultProfileChange) => void) => {
      const listener = (
        _event: Electron.IpcRendererEvent,
        route: DesktopProfileRoute | null,
        change?: DesktopDefaultProfileChange
      ) => callback(route, change)
      ipcRenderer.on('nyvora:profile:default:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:profile:default:changed', listener)
    },
    get: () => ipcRenderer.invoke('nyvora:profile:get'),
    remember: name => ipcRenderer.invoke('nyvora:profile:remember', name),
    importConnections: (record: Record<string, string>) =>
      ipcRenderer.invoke('nyvora:profile:connections:import', record),
    rememberConnection: (connectionId: string, profile: string) =>
      ipcRenderer.invoke('nyvora:profile:connections:remember', connectionId, profile),
    set: name => ipcRenderer.invoke('nyvora:profile:set', name)
  },
  // Main answers with its envelope (apps/shared/src/cloud-signin-ipc.ts): the
  // remote body, a refused Cloud sign-in, or an expected 404 (which Electron
  // would otherwise log with a stack), each its own variant, never by shape.
  api: request => ipcRenderer.invoke('nyvora:api', request).then(unwrapCloudSignInIpc),
  notify: payload => ipcRenderer.invoke('nyvora:notify', payload),
  notifySupported: () => ipcRenderer.invoke('nyvora:notify:supported'),
  claimStartupLatency: () => ipcRenderer.invoke('nyvora:startup-latency:claim'),
  requestMicrophoneAccess: () => ipcRenderer.invoke('nyvora:requestMicrophoneAccess'),
  readWindowBelow: () => ipcRenderer.invoke('nyvora:window:readBelow'),
  readFileDataUrl: filePath => ipcRenderer.invoke('nyvora:readFileDataUrl', filePath),
  readFileDataUrlForAttach: filePath => ipcRenderer.invoke('nyvora:readFileDataUrlForAttach', filePath),
  dataUrlReadMax: {
    get: () => ipcRenderer.invoke('nyvora:data-url-read-max:get'),
    set: maxMb => ipcRenderer.invoke('nyvora:data-url-read-max:set', maxMb)
  },
  readFileText: filePath => ipcRenderer.invoke('nyvora:readFileText', filePath),
  readPluginSource: (filePath: string) => ipcRenderer.invoke('nyvora:readPluginSource', filePath),
  selectPaths: options => ipcRenderer.invoke('nyvora:selectPaths', options),
  selectSavePath: options => ipcRenderer.invoke('nyvora:selectSavePath', options),
  saveTextFileAs: request => ipcRenderer.invoke('nyvora:saveTextFileAs', request),
  writeClipboard: text => ipcRenderer.invoke('nyvora:writeClipboard', text),
  readClipboard: () => ipcRenderer.invoke('nyvora:readClipboard'),
  saveGatewayFile: payload => ipcRenderer.invoke('nyvora:saveGatewayFile', payload),
  saveImageFromUrl: url => ipcRenderer.invoke('nyvora:saveImageFromUrl', url),
  contextMenuEdit: command => ipcRenderer.invoke('nyvora:context-menu:edit', command),
  contextMenuCopyImage: () => ipcRenderer.invoke('nyvora:context-menu:copy-image'),
  contextMenuSpellcheck: action => ipcRenderer.invoke('nyvora:context-menu:spellcheck', action),
  contextMenuGuestAddWord: payload => ipcRenderer.invoke('nyvora:context-menu:guest-add-word', payload),
  spellcheckDictionary: (op, word) => ipcRenderer.invoke('nyvora:spellcheck:dictionary', { op, word }),
  onContextMenuSpellcheck: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:context-menu-spellcheck', listener)

    return () => ipcRenderer.removeListener('nyvora:context-menu-spellcheck', listener)
  },
  saveImageBuffer: (data, ext, name) => ipcRenderer.invoke('nyvora:saveImageBuffer', { data, ext, name }),
  capturePreview: payload => ipcRenderer.invoke('nyvora:capturePreview', payload),
  savePastedText: text => ipcRenderer.invoke('nyvora:savePastedText', { text }),
  saveClipboardImage: () => ipcRenderer.invoke('nyvora:saveClipboardImage'),
  getPathForFile: file => {
    try {
      return webUtils.getPathForFile(file) || ''
    } catch {
      return ''
    }
  },
  normalizePreviewTarget: (target, baseDir) => ipcRenderer.invoke('nyvora:normalizePreviewTarget', target, baseDir),
  watchPreviewFile: url => ipcRenderer.invoke('nyvora:watchPreviewFile', url),
  watchDirectory: dir => ipcRenderer.invoke('nyvora:watchDirectory', dir),
  stopPreviewFileWatch: id => ipcRenderer.invoke('nyvora:stopPreviewFileWatch', id),
  setActiveWork: payload => ipcRenderer.send('nyvora:active-work', payload),
  scheduleStreamWorkWake: (token, delayMs) => ipcRenderer.send('nyvora:stream-work-wake', { token, delayMs }),
  onStreamWorkWake: callback => {
    const listener = (_event, token) => callback(token)
    ipcRenderer.on('nyvora:stream-work-ready', listener)

    return () => ipcRenderer.removeListener('nyvora:stream-work-ready', listener)
  },
  setTitleBarTheme: payload => ipcRenderer.send('nyvora:titlebar-theme', payload),
  setNativeTheme: mode => ipcRenderer.send('nyvora:native-theme', mode),
  setTranslucency: payload => ipcRenderer.send('nyvora:translucency', payload),
  setKeepAwake: mode => ipcRenderer.send('nyvora:keep-awake', mode),
  // Once per computer, after a timed sleep interrupted a turn with keep-awake off.
  onKeepAwakeOffer: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:keep-awake-offer', listener)

    return () => ipcRenderer.removeListener('nyvora:keep-awake-offer', listener)
  },
  minimizeToTray: {
    get: () => ipcRenderer.invoke('nyvora:minimize-to-tray:get'),
    set: on => ipcRenderer.invoke('nyvora:minimize-to-tray:set', on),
    onChanged: callback => {
      const listener = (_event, status) => callback(status)
      ipcRenderer.on('nyvora:minimize-to-tray:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:minimize-to-tray:changed', listener)
    }
  },
  gatewayService: {
    get: () => ipcRenderer.invoke('nyvora:gateway-service:get'),
    set: enabled => ipcRenderer.invoke('nyvora:gateway-service:set', enabled),
    onChanged: callback => {
      const listener = (_event: unknown, status: GatewayServiceStatus) => callback(status)
      ipcRenderer.on('nyvora:gateway-service:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:gateway-service:changed', listener)
    }
  } satisfies GatewayServiceBridge,
  setDisableF12: blocked => ipcRenderer.send('nyvora:devtools:disable-f12', blocked),
  setF12ShortcutActive: active => ipcRenderer.send('nyvora:f12ShortcutActive', Boolean(active)),
  onF12Shortcut: callback => {
    const listener = (_event, input) => callback(input)
    ipcRenderer.on('nyvora:f12-shortcut', listener)

    return () => ipcRenderer.removeListener('nyvora:f12-shortcut', listener)
  },
  setPreviewShortcutActive: active => ipcRenderer.send('nyvora:previewShortcutActive', Boolean(active)),
  setPreviewGuestHidden: (webContentsId, hidden) =>
    ipcRenderer.send('nyvora:preview-guest-hidden', { webContentsId, hidden: Boolean(hidden) }),
  beginPreviewGuestActivity: webContentsId => ipcRenderer.invoke('nyvora:preview-guest-activity:begin', webContentsId),
  endPreviewGuestActivity: token => ipcRenderer.invoke('nyvora:preview-guest-activity:end', token),
  executePreviewGuestScript: (token, code) => ipcRenderer.invoke('nyvora:preview-guest-activity:script', token, code),
  syncPreviewSignins: request => ipcRenderer.invoke('nyvora:preview-signins:sync', request),
  migratePreviewSigninsForProfile: (request: { oldProfile: string; newProfile: string }) =>
    ipcRenderer.invoke('nyvora:preview-signins:profile-renamed', request),
  dropPreviewSigninsForProfile: (request: { profile: string }) =>
    ipcRenderer.invoke('nyvora:preview-signins:profile-deleted', request),
  openExternal: url => ipcRenderer.invoke('nyvora:openExternal', url),
  freeTierChallenge: {
    // Load the account service's challenge page in a hidden window (revealed
    // only if the page asks for the human). Resolves with how it ended.
    run: request => ipcRenderer.invoke('nyvora:freeTierChallenge:run', request)
  },
  mcpOauth: {
    // One-shot loopback listener for MCP OAuth against remote backends: bind
    // on this machine, hand redirectUri to mcp.servers.oauth.start, then wait
    // for the provider redirect and relay code/state via oauth.callback.
    listen: () => ipcRenderer.invoke('nyvora:mcp-oauth:listen'),
    wait: (id, timeoutMs) => ipcRenderer.invoke('nyvora:mcp-oauth:wait', id, timeoutMs),
    cancel: id => ipcRenderer.invoke('nyvora:mcp-oauth:cancel', id)
  },
  openPreviewInBrowser: url => ipcRenderer.invoke('nyvora:openPreviewInBrowser', url),
  reachPreviewUrl: url => ipcRenderer.invoke('nyvora:preview:reach', url),
  setActiveConnectionRoute: route => ipcRenderer.send('nyvora:connection:active-route', route),
  fetchLinkTitle: url => ipcRenderer.invoke('nyvora:fetchLinkTitle', url),
  resolveFavicon: url => ipcRenderer.invoke('nyvora:resolveFavicon', url),
  sanitizeWorkspaceCwd: cwd => ipcRenderer.invoke('nyvora:workspace:sanitize', cwd),
  settings: {
    getDefaultProjectDir: () => ipcRenderer.invoke('nyvora:setting:defaultProjectDir:get'),
    setDefaultProjectDir: dir => ipcRenderer.invoke('nyvora:setting:defaultProjectDir:set', dir),
    pickDefaultProjectDir: () => ipcRenderer.invoke('nyvora:setting:defaultProjectDir:pick')
  },
  preparedSubmissions: {
    read: () => ipcRenderer.invoke('nyvora:prepared-submissions:read'),
    update: (key, entry) => ipcRenderer.invoke('nyvora:prepared-submissions:update', key, entry),
    compareAndSet: (key, expected, entry) =>
      ipcRenderer.invoke('nyvora:prepared-submissions:compare-and-set', key, expected, entry)
  },
  zoom: {
    // Current zoom of this window, as { level, percent }.
    get: () => ipcRenderer.invoke('nyvora:zoom:get'),
    // Synchronous zoom factor (1 = 100%). Coordinate math needs it in the
    // same tick as the event it converts, so no IPC round-trip here.
    factor: () => webFrame.getZoomFactor(),
    setPercent: percent => ipcRenderer.send('nyvora:zoom:set-percent', percent),
    // Fires on every zoom change, including the Ctrl/Cmd +/-/0 shortcuts,
    // so the settings UI can stay in sync with the keyboard.
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:zoom:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:zoom:changed', listener)
    }
  },
  revealLogs: () => ipcRenderer.invoke('nyvora:logs:reveal'),
  getRecentLogs: () => ipcRenderer.invoke('nyvora:logs:recent'),
  // Fire-and-forget: persists a renderer error-boundary catch (with component
  // stack) to desktop.log so crashes survive the window (#79428).
  reportRendererError: report => ipcRenderer.send('nyvora:logs:renderer-error', report),
  logLine: (line: string): void => ipcRenderer.send('nyvora:logs:renderer-line', line),
  readDir: dirPath => ipcRenderer.invoke('nyvora:fs:readDir', dirPath),
  gitRoot: startPath => ipcRenderer.invoke('nyvora:fs:gitRoot', startPath),
  revealPath: targetPath => ipcRenderer.invoke('nyvora:fs:reveal', targetPath),
  openDir: dirPath => ipcRenderer.invoke('nyvora:fs:openDir', dirPath),
  desktopPluginsRoot: () => ipcRenderer.invoke('nyvora:fs:desktopPluginsRoot'),
  reconcileDesktopPlugins: async () => (await ipcRenderer.invoke('nyvora:fs:reconcileDesktopPlugins')).published,
  reconcileDesktopPluginsReport: () => ipcRenderer.invoke('nyvora:fs:reconcileDesktopPlugins'),
  logsRoot: (profile?: string) => ipcRenderer.invoke('nyvora:fs:logsRoot', profile),
  renamePath: (targetPath, newName) => ipcRenderer.invoke('nyvora:fs:rename', targetPath, newName),
  writeTextFile: (filePath, content) => ipcRenderer.invoke('nyvora:fs:writeText', filePath, content),
  trashPath: targetPath => ipcRenderer.invoke('nyvora:fs:trash', targetPath),
  pluginFiles: {
    request: (pluginId, labels) => ipcRenderer.invoke('nyvora:pluginFiles:request', pluginId, labels),
    grants: pluginId => ipcRenderer.invoke('nyvora:pluginFiles:grants', pluginId),
    revoke: (pluginId, folderId) => ipcRenderer.invoke('nyvora:pluginFiles:revoke', pluginId, folderId),
    op: (pluginId, request) => ipcRenderer.invoke('nyvora:pluginFiles:op', pluginId, request),
    onChanged: callback => {
      const listener = (_event, change) => callback(change)
      ipcRenderer.on('nyvora:pluginFiles:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:pluginFiles:changed', listener)
    }
  },
  git: {
    worktreeList: repoPath => ipcRenderer.invoke('nyvora:git:worktreeList', repoPath),
    worktreeAdd: (repoPath, options) => ipcRenderer.invoke('nyvora:git:worktreeAdd', repoPath, options),
    worktreeRemove: (repoPath, worktreePath, options) =>
      ipcRenderer.invoke('nyvora:git:worktreeRemove', repoPath, worktreePath, options),
    branchSwitch: (repoPath, branch) => ipcRenderer.invoke('nyvora:git:branchSwitch', repoPath, branch),
    branchList: repoPath => ipcRenderer.invoke('nyvora:git:branchList', repoPath),
    baseBranchList: repoPath => ipcRenderer.invoke('nyvora:git:baseBranchList', repoPath),
    repoStatus: repoPath => ipcRenderer.invoke('nyvora:git:repoStatus', repoPath),
    fileDiff: (repoPath, filePath) => ipcRenderer.invoke('nyvora:git:fileDiff', repoPath, filePath),
    scanRepos: (roots, options) => ipcRenderer.invoke('nyvora:git:scanRepos', roots, options),
    review: {
      list: (repoPath, scope, baseRef) => ipcRenderer.invoke('nyvora:git:review:list', repoPath, scope, baseRef),
      diff: (repoPath, filePath, scope, baseRef, staged) =>
        ipcRenderer.invoke('nyvora:git:review:diff', repoPath, filePath, scope, baseRef, staged),
      stage: (repoPath, filePath) => ipcRenderer.invoke('nyvora:git:review:stage', repoPath, filePath),
      unstage: (repoPath, filePath) => ipcRenderer.invoke('nyvora:git:review:unstage', repoPath, filePath),
      revert: (repoPath, filePath) => ipcRenderer.invoke('nyvora:git:review:revert', repoPath, filePath),
      revParse: (repoPath, ref) => ipcRenderer.invoke('nyvora:git:review:revParse', repoPath, ref),
      commit: (repoPath, message, push) => ipcRenderer.invoke('nyvora:git:review:commit', repoPath, message, push),
      commitContext: repoPath => ipcRenderer.invoke('nyvora:git:review:commitContext', repoPath),
      push: repoPath => ipcRenderer.invoke('nyvora:git:review:push', repoPath),
      shipInfo: repoPath => ipcRenderer.invoke('nyvora:git:review:shipInfo', repoPath),
      prList: (repoPath, branches, numbers) =>
        ipcRenderer.invoke('nyvora:git:review:prList', repoPath, branches, numbers),
      createPr: repoPath => ipcRenderer.invoke('nyvora:git:review:createPr', repoPath)
    }
  },
  terminal: {
    attach: id => ipcRenderer.invoke('nyvora:terminal:attach', id),
    cwd: id => ipcRenderer.invoke('nyvora:terminal:cwd', id),
    dispose: id => ipcRenderer.invoke('nyvora:terminal:dispose', id),
    resize: (id, size) => ipcRenderer.invoke('nyvora:terminal:resize', id, size),
    start: options => ipcRenderer.invoke('nyvora:terminal:start', options),
    write: (id, data) => ipcRenderer.invoke('nyvora:terminal:write', id, data),
    onData: (id, callback) => {
      const channel = `nyvora:terminal:${id}:data`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    },
    onExit: (id, callback) => {
      const channel = `nyvora:terminal:${id}:exit`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    }
  },
  userDevice: {
    state: () => ipcRenderer.invoke('nyvora:user-device:state'),
    setMode: (agent, mode) => ipcRenderer.invoke('nyvora:user-device:set-mode', agent, mode),
    forgetAgent: (agent, renamedTo) => ipcRenderer.invoke('nyvora:user-device:forget-agent', agent, renamedTo),
    authorize: (params, agent) => ipcRenderer.invoke('nyvora:user-device:authorize', params, agent),
    grant: (agent, sessionId, scope) => ipcRenderer.invoke('nyvora:user-device:grant', agent, sessionId, scope),
    exec: (params, agent) => ipcRenderer.invoke('nyvora:user-device:exec', params, agent),
    cancel: (params, agent) => ipcRenderer.invoke('nyvora:user-device:cancel', params, agent),
    release: (params, agent) => ipcRenderer.invoke('nyvora:user-device:release', params, agent),
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:user-device:changed', listener)

      return () => ipcRenderer.removeListener('nyvora:user-device:changed', listener)
    }
  },
  onClosePreviewRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:close-preview-requested', listener)

    return () => ipcRenderer.removeListener('nyvora:close-preview-requested', listener)
  },
  onPreviewNav: callback => {
    const listener = (_event, command) => callback(command)
    ipcRenderer.on('nyvora:preview-nav', listener)

    return () => ipcRenderer.removeListener('nyvora:preview-nav', listener)
  },
  onOpenFolderRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:open-folder-requested', listener)

    return () => ipcRenderer.removeListener('nyvora:open-folder-requested', listener)
  },
  onOpenUpdatesRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:open-updates', listener)

    return () => ipcRenderer.removeListener('nyvora:open-updates', listener)
  },
  onDeepLink: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:deep-link', listener)

    return () => ipcRenderer.removeListener('nyvora:deep-link', listener)
  },
  signalDeepLinkReady: () => ipcRenderer.invoke('nyvora:deep-link-ready'),
  // A pop-out's Sign in to Nous: the main window runs it (electron/cloud-signin-window.ts).
  requestCloudSignIn: () => ipcRenderer.send('nyvora:cloud-signin:request'),
  takeCloudSignInRequest: () => ipcRenderer.invoke('nyvora:cloud-signin:take'),
  onCloudSignInRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:cloud-signin:start', listener)

    return () => ipcRenderer.removeListener('nyvora:cloud-signin:start', listener)
  },
  // The main window's sign-in succeeded: every window hears it (a parked Cloud machine redials).
  cloudSignInDone: () => ipcRenderer.send('nyvora:cloud-signin:done'),
  onCloudSignedIn: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:cloud-signin:signed-in', listener)

    return () => ipcRenderer.removeListener('nyvora:cloud-signin:signed-in', listener)
  },
  probePluginRepo: payload => ipcRenderer.invoke('nyvora:plugin:probe', payload),
  installDesktopPlugin: payload => ipcRenderer.invoke('nyvora:plugin:installDesktop', payload),
  removeDesktopPlugin: payload => ipcRenderer.invoke('nyvora:plugin:removeDesktop', payload),
  onWindowStateChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:window-state-changed', listener)

    return () => ipcRenderer.removeListener('nyvora:window-state-changed', listener)
  },
  onFocusSession: callback => {
    const listener = (_event, sessionId) => callback(sessionId)
    ipcRenderer.on('nyvora:focus-session', listener)

    return () => ipcRenderer.removeListener('nyvora:focus-session', listener)
  },
  onNotificationAction: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:notification-action', listener)

    return () => ipcRenderer.removeListener('nyvora:notification-action', listener)
  },
  onNotificationActivate: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:notification-activate', listener)

    return () => ipcRenderer.removeListener('nyvora:notification-activate', listener)
  },
  onExternalOpenFailed: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:external-open-failed', listener)

    return () => ipcRenderer.removeListener('nyvora:external-open-failed', listener)
  },
  onPreviewFileChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:preview-file-changed', listener)

    return () => ipcRenderer.removeListener('nyvora:preview-file-changed', listener)
  },
  onBackendExit: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:backend-exit', listener)

    return () => ipcRenderer.removeListener('nyvora:backend-exit', listener)
  },
  // Soft gateway-mode apply finished tearing down the primary backend. Renderer
  // should wipe session lists + re-dial without a window reload. `detail.profile`
  // names the one profile whose route moved (a plugin's setProfileBackend).
  onConnectionApplied: callback => {
    const listener = (_event, detail) => callback(detail && typeof detail === 'object' ? detail : {})
    ipcRenderer.on('nyvora:connection:applied', listener)

    return () => ipcRenderer.removeListener('nyvora:connection:applied', listener)
  },
  onPowerResume: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:power-resume', listener)

    return () => ipcRenderer.removeListener('nyvora:power-resume', listener)
  },
  // AC ↔ battery transitions; renderers slow their backstop polls on battery.
  getOnBattery: () => ipcRenderer.invoke('nyvora:power-battery:get'),
  onBatteryChanged: callback => {
    const listener = (_event, onBattery) => callback(Boolean(onBattery))
    ipcRenderer.on('nyvora:power-battery', listener)

    return () => ipcRenderer.removeListener('nyvora:power-battery', listener)
  },
  // Whether the user is at this computer, by the OS idle clock where one is trustworthy.
  presence: {
    get: () => ipcRenderer.invoke('nyvora:presence:get'),
    onChange: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('nyvora:presence', listener)

      return () => ipcRenderer.removeListener('nyvora:presence', listener)
    }
  },
  onBootProgress: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:boot-progress', listener)

    return () => ipcRenderer.removeListener('nyvora:boot-progress', listener)
  },
  // First-launch bootstrap progress -- emitted by the install.ps1 stage
  // runner in main.ts (apps/desktop/electron/bootstrap-runner.ts).
  // Renderer's install overlay subscribes to live events and queries the
  // current snapshot via getBootstrapState() to recover after a devtools
  // reload mid-bootstrap.
  getBootstrapState: () => ipcRenderer.invoke('nyvora:bootstrap:get'),
  probeLocalBackend: () => ipcRenderer.invoke('nyvora:local-backend:probe'),
  continueBootstrapLocal: () => ipcRenderer.invoke('nyvora:bootstrap:continue-local'),
  recycleBackend: profile => ipcRenderer.invoke('nyvora:backend:recycle', profile),
  resetBootstrap: () => ipcRenderer.invoke('nyvora:bootstrap:reset'),
  updateHold: {
    recheck: () => ipcRenderer.invoke('nyvora:update-hold:recheck'),
    quit: () => ipcRenderer.invoke('nyvora:update-hold:quit'),
    startAnyway: (request: { holdId: string; confirmed: true }) =>
      ipcRenderer.invoke('nyvora:update-hold:start-anyway', request)
  },
  repairBootstrap: () => ipcRenderer.invoke('nyvora:bootstrap:repair'),
  cancelBootstrap: () => ipcRenderer.invoke('nyvora:bootstrap:cancel'),
  onBootstrapEvent: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nyvora:bootstrap:event', listener)

    return () => ipcRenderer.removeListener('nyvora:bootstrap:event', listener)
  },
  getVersion: (scope?: { connectionId?: string; profile?: string }) => ipcRenderer.invoke('nyvora:version', scope),
  relaunchApp: () => ipcRenderer.invoke('nyvora:app:relaunch'),
  getMachineProfile: () => ipcRenderer.invoke('nyvora:machine:profile'),
  getRemoteDisplayReason: () => ipcRenderer.invoke('nyvora:get-remote-display-reason'),
  uninstall: {
    summary: () => ipcRenderer.invoke('nyvora:uninstall:summary'),
    run: mode => ipcRenderer.invoke('nyvora:uninstall:run', { mode }),
    openAppsSettings: () => ipcRenderer.invoke('nyvora:uninstall:openAppsSettings')
  },
  updates: {
    check: opts => ipcRenderer.invoke('nyvora:updates:check', opts),
    apply: opts => ipcRenderer.invoke('nyvora:updates:apply', opts),
    setChannel: name => ipcRenderer.invoke('nyvora:updates:channel:set', name),
    getPrestage: () => ipcRenderer.invoke('nyvora:updates:prestage:get'),
    setPrestage: enabled => ipcRenderer.invoke('nyvora:updates:prestage:set', enabled),
    onStatus: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:updates:status', listener)

      return () => ipcRenderer.removeListener('nyvora:updates:status', listener)
    },
    onProgress: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nyvora:updates:progress', listener)

      return () => ipcRenderer.removeListener('nyvora:updates:progress', listener)
    },
    takePendingRun: () => ipcRenderer.invoke('nyvora:updates:metric:take'),
    ackPendingRun: sent => ipcRenderer.invoke('nyvora:updates:metric:ack', sent),
    onPendingRun: callback => {
      const listener = () => callback()
      ipcRenderer.on('nyvora:updates:metric:pending', listener)

      return () => ipcRenderer.removeListener('nyvora:updates:metric:pending', listener)
    }
  },
  desktopMetrics: {
    setEnabled: (on, profile) => ipcRenderer.invoke('nyvora:desktop-metrics:set-enabled', on, profile),
    takeRendererCrashes: () => ipcRenderer.invoke('nyvora:desktop-metrics:crash:take'),
    ackRendererCrashes: sent => ipcRenderer.invoke('nyvora:desktop-metrics:crash:ack', sent)
  },
  themes: {
    fetchMarketplace: id => ipcRenderer.invoke('nyvora:vscode-theme:fetch', id),
    searchMarketplace: query => ipcRenderer.invoke('nyvora:vscode-theme:search', query)
  },
  // Find-in-page (Ctrl/Cmd+F): delegates to Electron's
  // webContents.findInPage on the IPC sender's window so a Cmd+F pressed
  // in a secondary session window searches THAT window, not the primary.
  // `onFoundInPage` returns the unsubscribe fn; the renderer wires it via
  // `initFindInPageListener` in store/find-in-page.ts and tears it down
  // when the FindBar unmounts.
  findInPage: (query, options) => ipcRenderer.invoke('nyvora:find-in-page', query, options),
  stopFindInPage: () => ipcRenderer.invoke('nyvora:stop-find-in-page'),
  onFoundInPage: callback => {
    const listener = (_event, result) => callback(result)
    ipcRenderer.on('nyvora:found-in-page', listener)

    return () => ipcRenderer.removeListener('nyvora:found-in-page', listener)
  },
  // Main-process `before-input-event` forwards Ctrl/Cmd+F here so renderer
  // can open the FindBar even when the GTK compositor has already grabbed
  // the chord at the windowing layer (#81727).
  onOpenFindBarRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nyvora:open-find-bar', listener)

    return () => ipcRenderer.removeListener('nyvora:open-find-bar', listener)
  }
})
