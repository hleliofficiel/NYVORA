import type { Translations } from './types'

// The boot screen's copy (including the update-hold screen), composed by en.ts.
export const enBoot = {
  boot: {
    ready: 'NYVORA Desktop is ready',
    loadingDesktopHeadline: 'Loading the desktop app...',
    loadingSubtitle: 'It opens here as soon as your agent is ready. This can take a moment.',
    desktopBootFailedWithMessage: message => `Desktop boot failed: ${message}`,
    steps: {
      connectingGateway: 'Connecting live desktop gateway',
      loadingSettings: 'Loading NYVORA settings',
      loadingSessions: 'Loading recent sessions',
      retryingRemoteBackend: 'Reconnecting to the remote NYVORA backend…',
      startingDesktopConnection: 'Starting desktop connection',
      startingNyvoraDesktop: 'Starting NYVORA Desktop…'
    },
    // The Webapp's boot copy: a browser tab does not name the Desktop app (lib/boot-copy).
    webapp: {
      ready: 'NYVORA is ready',
      loadingHeadline: 'Loading the web app...',
      steps: {
        startingConnection: 'Starting connection',
        startingNyvora: 'Starting NYVORA…'
      }
    },
    errors: {
      backgroundExited:
        'The service that runs your chats closed unexpectedly. Restart it to keep going — your chats and settings are safe.',
      backgroundExitedDuringStartup: 'NYVORA stopped right after it started.',
      backendStopped: 'NYVORA stopped working in the background',
      restartHermes: 'Restart NYVORA',
      openLogs: 'Open logs',
      desktopBootFailed: "NYVORA couldn't start",
      gatewayConnectionLost: 'NYVORA lost its connection',
      gatewayConnectionLostDetail:
        'Still trying to reconnect. You can keep reading and drafting. If this keeps up, reconnect now or check your connection settings.',
      reconnectNow: 'Reconnect now',
      connectionSettings: 'Connection settings',
      gatewaySignInRequired: 'Your remote NYVORA signed you out',
      gatewaySignInRequiredDetail: 'Sign in again to reconnect. Your chats and settings are safe.',
      signInAgain: 'Sign in again',
      ipcBridgeUnavailable: "NYVORA Desktop couldn't talk to its own background layer. Restart the app."
    },
    // Plain causes for a local backend boot failure (`classifyBootFailure`);
    // the raw output stays behind "Show recent logs".
    causes: {
      exitedEarly: "NYVORA's background service stopped right after starting.",
      timedOut: "NYVORA's background service didn't answer in time.",
      permission: "NYVORA couldn't write to its data folder (permission problem).",
      diskFull: 'The disk is full, so NYVORA could not start.',
      portInUse: 'Another program is using the network port NYVORA needs.',
      installMissing: "Part of NYVORA's installation is missing. Choose Repair install to put it back."
    },
    failure: {
      title: "NYVORA couldn't start",
      description:
        "NYVORA's background service didn't come up. Try one of the recovery steps below. Nothing here deletes your chats or settings.",
      details: 'Details',
      remoteTitle: 'Remote gateway sign-in required',
      remoteDescription:
        'Your remote gateway session has expired. Sign in again to reconnect. Nothing here deletes your chats or settings.',
      webappTitle: 'Sign in to NYVORA',
      webappDescription: 'Run nyvora webapp on this computer to sign this browser in.',
      retry: 'Retry',
      repairInstall: 'Repair install',
      useLocalGateway: 'Use local gateway',
      gatewaySettings: 'Gateway settings',
      back: 'Back',
      openLogs: 'Open logs',
      repairHint: 'Repair re-runs the installer and can take a few minutes on a fresh machine.',
      bundledReinstallHint:
        'This bundled install can’t repair itself from inside the app — reinstall the app to restore its backend.',
      reinstallApp: 'Reinstall the app',
      remoteSignInHint: signInLabel =>
        `Signs out of the saved remote browser session, then opens ${signInLabel}. Use local gateway to switch to the bundled backend instead.`,
      signOutAndSignIn: 'Sign out & sign in',
      remoteFailureHint: 'Check the gateway URL and sign-in under Gateway settings, or switch to the local gateway.',
      cloudDownTitle: 'Configured cloud agent is unavailable',
      cloudDownDescription: 'You can retry the connection or switch to the local backend. Check the connection settings if the details need updating.',
      cloudDownHint: 'You can retry the connection or switch to the local backend. Check the connection settings if the details need updating.',
      cloudDownCheckPortal: 'Check service status',
      cloudDownDiscord: 'Get support',
      hideRecentLogs: 'Hide recent logs',
      showRecentLogs: 'Show recent logs',
      signedInTitle: 'Signed in',
      signedInMessage: 'Reconnecting to the remote gateway…',
      signInIncompleteTitle: 'Sign-in incomplete',
      signInIncompleteMessage: 'The login window closed before authentication finished.',
      browserSignInIncompleteMessage: 'Sign-in was not completed in the browser.',
      signInFailed: 'Sign-in failed',
      signInToRemoteGateway: 'Sign in to remote gateway',
      signInWithProvider: provider => `Sign in with ${provider}`,
      identityProvider: 'your identity provider'
    },
    updateHold: {
      title: 'An earlier update still holds NYVORA',
      titleUnverified: "NYVORA can't confirm the last update finished",
      description:
        "NYVORA is holding off on starting so it can't load files an update may still be changing. It starts by itself as soon as the hold ends.",
      heldByProcess: pid =>
        `The update (process ${pid}) exited, but a process it started still holds the NYVORA install.`,
      heldUnknown: 'An update exited, but a process it started still holds the NYVORA install.',
      unverified: "The update helper couldn't check who owns the NYVORA install right now. NYVORA keeps checking.",
      since: time => `Waiting since ${time}`,
      lastChecked: time => `Last checked ${time}`,
      recoveryHint:
        'This usually clears in a few minutes. If it does not: quit NYVORA, end leftover git or nyvora processes (or restart the computer), then open NYVORA again.',
      checkAgain: 'Check again',
      quit: 'Quit NYVORA',
      openLogs: 'Open logs',
      startAnyway: 'Start anyway…',
      confirmTitle: 'Start NYVORA while the update still holds it?',
      confirmBody:
        "The leftover update process may still be changing NYVORA's files. Starting now can load a half-updated install, which may not work until you run the update again. NYVORA records this choice in its log and leaves the update marker in place.",
      confirmKeepWaiting: 'Keep waiting',
      confirmStart: 'Start anyway',
      startAnywayRefused: 'What holds the install changed before NYVORA could start. Review it and try again.'
    }
  }
} satisfies Pick<Translations, 'boot'>
