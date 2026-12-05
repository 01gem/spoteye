const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/
const YOUTUBE_HOSTS = new Set(['youtube.com', 'music.youtube.com', 'm.youtube.com'])

/**
 * The 11-character video id from a YouTube / YouTube Music link, or null.
 * Accepts watch?v=ID (youtube.com, music.youtube.com, m.youtube.com), youtu.be/ID,
 * youtube.com/shorts/ID, and a bare id.
 */
export function videoIdFromLink(text: string): string | null {
  const input = text.trim()
  if (VIDEO_ID.test(input)) return input
  let url: URL
  try {
    url = new URL(/^https?:\/\//i.test(input) ? input : `https://${input}`)
  } catch {
    return null
  }
  const host = url.hostname.toLowerCase().replace(/^www\./, '')
  let id: string | null = null
  if (host === 'youtu.be') {
    id = url.pathname.split('/')[1] ?? null
  } else if (YOUTUBE_HOSTS.has(host)) {
    const shorts = /^\/shorts\/([^/]+)/.exec(url.pathname)
    id = url.pathname === '/watch' ? url.searchParams.get('v') : (shorts?.[1] ?? null)
  }
  return id !== null && VIDEO_ID.test(id) ? id : null
}

/** Mirrors backend link_parser: YouTube links that can't become a job. */
function playlistProblem(id: string): string | null {
  if (['LL', 'WL', 'LM'].includes(id))
    return 'Liked videos and Watch later are private. Copy the songs to a public or unlisted playlist.'
  if (id.startsWith('RD') && !id.startsWith('RDCLAK'))
    return "YouTube Mix and radio playlists never end. Save the songs to a playlist of your own."
  return null
}

/**
 * Check a pasted YouTube / YouTube Music link for the download form.
 * Returns null if it isn't a YouTube link, '' if it is usable, or an error message.
 */
export function checkYouTubeLink(text: string): string | null {
  let url: URL
  try {
    url = new URL(text.trim())
  } catch {
    return null
  }
  const host = url.hostname.toLowerCase().replace(/^www\./, '')
  if (host !== 'youtu.be' && !YOUTUBE_HOSTS.has(host)) return null
  const list = url.searchParams.get('list') ?? (/^\/browse\/VL(.+)$/.exec(url.pathname)?.[1] ?? null)
  if (list) return playlistProblem(list) ?? ''
  if (url.pathname === '/playlist') return 'This YouTube playlist link has no list= id.'
  return videoIdFromLink(text) ? '' : 'Paste a YouTube playlist link (youtube.com/playlist?list=…) or a video link.'
}

export const youtubeWatchUrl = (videoId: string): string => `https://www.youtube.com/watch?v=${videoId}`
