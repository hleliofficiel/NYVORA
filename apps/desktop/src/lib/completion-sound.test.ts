// @vitest-environment jsdom
// Check completion cue ownership races without opening a real audio device.
import { afterEach, expect, it, vi } from 'vitest'

import { getAudioContext } from '@/lib/audio-context'
import { disposeActiveBrowserClientLogs } from '@/lib/browser-client-logs'
import { installBrowserDesktopBridge } from '@/lib/browser-desktop-bridge'
import {
  $completionSoundVariantId,
  DEFAULT_COMPLETION_SOUND_VARIANT_ID,
  NO_COMPLETION_SOUND_VARIANT_ID
} from '@/store/completion-sound'
import { $hapticsMuted, setHapticsMuted } from '@/store/haptics'
import { clearWebappSession, seedWebappSession } from '@/test/webapp-session'

import { playCompletionSound, previewCompletionSound } from './completion-sound'

vi.mock('@/lib/audio-context', () => ({ getAudioContext: vi.fn(() => null) }))

const original = window.nyvoraDesktop

afterEach(() => {
  window.nyvoraDesktop = original
  setHapticsMuted(false)
  $completionSoundVariantId.set(DEFAULT_COMPLETION_SOUND_VARIANT_ID)
  vi.clearAllMocks()
})

it('rechecks mute after ownership resolves, including a failed claim and a later retry', async () => {
  for (const fail of [false, true]) {
    let resolve!: (owns: boolean) => void
    let reject!: (error: Error) => void

    const pending = new Promise<boolean>((yes, no) => {
      resolve = yes
      reject = no
    })

    const claim = vi.fn(() => pending)
    window.nyvoraDesktop = { ...original, claimAmbientCue: claim }
    setHapticsMuted(false)
    playCompletionSound('session')
    expect(claim).toHaveBeenCalledWith('sound:session')
    setHapticsMuted(true)

    if (fail) {
      reject(new Error('Ownership bridge unavailable'))
    } else {
      resolve(true)
    }

    // Drain the real ownership helper and its completion callback.
    await pending.catch(() => undefined)
    await Promise.resolve()
    expect(getAudioContext).not.toHaveBeenCalled()
    playCompletionSound('session')
    expect(claim).toHaveBeenCalledTimes(1)
  }

  setHapticsMuted(false)
  window.nyvoraDesktop = { ...original, claimAmbientCue: vi.fn(async () => true) }
  playCompletionSound('session')
  await Promise.resolve()
  await Promise.resolve()
  expect(getAudioContext).toHaveBeenCalledTimes(1)
  expect($hapticsMuted.get()).toBe(false)
})

it('stays silent on None and never claims the cue from an audible peer', () => {
  const claim = vi.fn(async () => true)
  window.nyvoraDesktop = { ...original, claimAmbientCue: claim }
  $completionSoundVariantId.set(NO_COMPLETION_SOUND_VARIANT_ID)

  playCompletionSound('session')
  previewCompletionSound()

  expect(claim).not.toHaveBeenCalled()
  expect(getAudioContext).not.toHaveBeenCalled()
})

it('does not let a suspended browser-bridge tab steal the completion sound from a playable peer (including when userActivation is absent)', async () => {
  const originalActivation = Object.getOwnPropertyDescriptor(navigator, 'userActivation')
  const originalAutoplayPolicy = Object.getOwnPropertyDescriptor(navigator, 'getAutoplayPolicy')
  const originalAudioCtx = Object.getOwnPropertyDescriptor(window, 'AudioContext')
  window.localStorage.clear()
  seedWebappSession('served-token')

  try {
    let audioState: AudioContextState = 'suspended'
    const close = vi.fn(async () => undefined)

    Object.defineProperty(window, 'AudioContext', {
      configurable: true,
      value: class ProbeAudioContext {
        close = close
        get state() {
          return audioState
        }
      }
    })

    Reflect.deleteProperty(window, 'nyvoraDesktop')
    expect(installBrowserDesktopBridge()).toBe(true)
    const suspendedBridge = window.nyvoraDesktop!
    const suspendedClaimSpy = vi.spyOn(suspendedBridge, 'claimAmbientCue')

    Reflect.deleteProperty(window, 'nyvoraDesktop')
    expect(installBrowserDesktopBridge()).toBe(true)
    const playableBridge = window.nyvoraDesktop!

    // Case 1: userActivation.hasBeenActive === false with suspended AudioContext bails before claiming.
    Object.defineProperty(navigator, 'userActivation', {
      configurable: true,
      value: { hasBeenActive: false, isActive: false }
    })
    window.nyvoraDesktop = suspendedBridge
    playCompletionSound('autoplay-session')
    await new Promise(resolve => setTimeout(resolve, 40))
    expect(suspendedClaimSpy).not.toHaveBeenCalled()
    expect(getAudioContext).not.toHaveBeenCalled()

    // Case 2: userActivation API absent altogether with suspended AudioContext also bails before claiming.
    Object.defineProperty(navigator, 'userActivation', {
      configurable: true,
      value: undefined
    })
    playCompletionSound('autoplay-session')
    await new Promise(resolve => setTimeout(resolve, 40))
    expect(suspendedClaimSpy).not.toHaveBeenCalled()
    expect(getAudioContext).not.toHaveBeenCalled()

    // Playable peer tab (userActivation.hasBeenActive === true) still claims and plays once.
    Object.defineProperty(navigator, 'userActivation', {
      configurable: true,
      value: { hasBeenActive: true, isActive: false }
    })
    window.nyvoraDesktop = playableBridge
    playCompletionSound('autoplay-session')

    await vi.waitFor(() => {
      expect(getAudioContext).toHaveBeenCalledTimes(1)
    })

    // A tab with userActivation absent whose AudioContext starts running (autoplay allowed) still plays.
    Object.defineProperty(navigator, 'userActivation', {
      configurable: true,
      value: undefined
    })
    audioState = 'running'
    window.nyvoraDesktop = suspendedBridge
    playCompletionSound('autoplay-running-session')

    await vi.waitFor(() => {
      expect(getAudioContext).toHaveBeenCalledTimes(2)
    })

    // Firefox-style getAutoplayPolicy('audiocontext') === 'allowed' also allows playing.
    audioState = 'suspended'
    Object.defineProperty(navigator, 'getAutoplayPolicy', {
      configurable: true,
      value: () => 'allowed'
    })
    playCompletionSound('autoplay-policy-session')

    await vi.waitFor(() => {
      expect(getAudioContext).toHaveBeenCalledTimes(3)
    })
  } finally {
    if (originalActivation) {
      Object.defineProperty(navigator, 'userActivation', originalActivation)
    } else {
      Reflect.deleteProperty(navigator, 'userActivation')
    }

    if (originalAutoplayPolicy) {
      Object.defineProperty(navigator, 'getAutoplayPolicy', originalAutoplayPolicy)
    } else {
      Reflect.deleteProperty(navigator, 'getAutoplayPolicy')
    }

    if (originalAudioCtx) {
      Object.defineProperty(window, 'AudioContext', originalAudioCtx)
    } else {
      Reflect.deleteProperty(window, 'AudioContext')
    }

    disposeActiveBrowserClientLogs()
    clearWebappSession()
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-nyvora-desktop-host')
  }
})

it('plays the turn-end sound once when two browser-bridge tabs observe the same session', async () => {
  window.localStorage.clear()
  seedWebappSession('served-token')

  try {
    Reflect.deleteProperty(window, 'nyvoraDesktop')
    expect(installBrowserDesktopBridge()).toBe(true)
    const firstBridge = window.nyvoraDesktop!

    Reflect.deleteProperty(window, 'nyvoraDesktop')
    expect(installBrowserDesktopBridge()).toBe(true)
    const secondBridge = window.nyvoraDesktop!

    window.nyvoraDesktop = firstBridge
    playCompletionSound('shared-session')
    window.nyvoraDesktop = secondBridge
    playCompletionSound('shared-session')

    await vi.waitFor(() => {
      expect(getAudioContext).toHaveBeenCalledTimes(1)
    })
    // Give any duplicate async claim a chance to settle too.
    await new Promise(resolve => setTimeout(resolve, 60))
    expect(getAudioContext).toHaveBeenCalledTimes(1)
  } finally {
    disposeActiveBrowserClientLogs()
    clearWebappSession()
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-nyvora-desktop-host')
  }
})
