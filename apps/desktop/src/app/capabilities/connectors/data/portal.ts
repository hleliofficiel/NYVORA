import { openExternalLink } from '@/lib/external-link'

const CONNECTORS_PATH = '/connectors'

const adminUrl = (base: string): string => {
  const origin = base.replace(/\/+$/, '')

  return origin ? `${origin}${CONNECTORS_PATH}` : ''
}

export async function openConnectorsAdmin(): Promise<void> {
  let url = ''

  try {
    const status = await window.nyvoraDesktop?.cloud?.status()

    if (status?.portalBaseUrl) {
      url = adminUrl(status.portalBaseUrl)
    }
  } catch {
    // Unconfigured: there is no hosted connectors admin to open.
  }

  if (url) {
    openExternalLink(url)
  }
}
