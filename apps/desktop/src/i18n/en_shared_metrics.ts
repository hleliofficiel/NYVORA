import type { Translations } from './types'

export const enSharedMetrics: Translations['sharedMetrics'] = {
  consentTitle: 'Share usage stats?',
  dialogTitle: 'Usage stats',
  consentBody:
    'NYVORA can count how you use it: session length, which models and tools run, and when something fails. It never records your messages, files, paths or error text.',
  whatIsCollected: 'What is counted',
  collectedActivity: 'Sessions: length, outcome, error type, active time per day',
  collectedModels: 'Models: which ones, token totals',
  collectedNames: 'Features: built-in tools, commands and app areas used, settings changed or turned off',
  collectedMilestones: 'Setup: which steps finished, provider connections, how many skills, plugins and jobs',
  collectedReliability: 'App health: crashes, startup and reply speed, updates, messaging connections, how many gateways of each type you connect to, how they sign in and start up, and whether connecting works',
  collectedUsage: 'Agent quality: missed edits, broken tool calls, stuck loops, cost per task',
  collectedMachine: 'Machine: OS, RAM range, GPU type, NYVORA version, local model use',
  sending:
    'If you share, NYVORA sends stats to its servers once a day with a random ID for this profile. Apart from a one-time note that NYVORA was installed, stats from before you opt in are never sent. Change this anytime in Settings.',
  readDocs: 'Read the full details',
  share: 'Share with NYVORA',
  off: 'No thanks',
  saveFailed: 'Couldn’t save your choice',
  sendLabel: 'Share usage stats with NYVORA',
  sendDesc:
    'Counts only, sent once a day with a random ID for this profile. Never your messages, files, paths or error text.',
  unavailable: 'Update the NYVORA backend to change this setting.',
  stripBody: 'Counts only. Never your messages or files.',
  stripReaskBody: 'Asking once more: an earlier version could save “No thanks” before you saw this.',
  stripChoices: { share: 'Share with NYVORA', off: 'No thanks' },
  stripDetails: 'Details'
}
