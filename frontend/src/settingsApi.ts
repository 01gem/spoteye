import { detailText, request } from './api'

/** GET /api/settings. */
export interface Settings {
  spotify_client_id: string
  output_dir: string
  cookies_file: string | null
  max_workers: number
  match_retry_days: number
  /** COOKIES_FILE comes from a YouTube Premium / YouTube Music Premium account (AAC 256k). */
  youtube_premium: boolean
  /** Startup pop-up answers; null = not answered yet (the pop-up shows). */
  spotify_premium: boolean | null
  youtube_premium_account: boolean | null
  /** Where .env, the sign-in, the database and logs live. */
  app_home: string
  frozen: boolean
}

/** PUT /api/settings takes the whole editable form. */
export type SettingsForm = Pick<
  Settings,
  'spotify_client_id' | 'output_dir' | 'cookies_file' | 'max_workers' | 'match_retry_days' | 'youtube_premium'
>

export type FieldErrors = Partial<Record<keyof SettingsForm, string>>

export const toForm = (s: Settings): SettingsForm => ({
  spotify_client_id: s.spotify_client_id,
  output_dir: s.output_dir,
  cookies_file: s.cookies_file,
  max_workers: s.max_workers,
  match_retry_days: s.match_retry_days,
  youtube_premium: s.youtube_premium,
})

/** The form as typed (numbers stay text until saved; youtube_premium is 'true' / 'false'). */
export type Draft = Record<keyof SettingsForm, string>

export const toDraft = (s: Settings): Draft => ({
  spotify_client_id: s.spotify_client_id,
  output_dir: s.output_dir,
  cookies_file: s.cookies_file ?? '',
  max_workers: String(s.max_workers),
  match_retry_days: String(s.match_retry_days),
  youtube_premium: String(s.youtube_premium),
})

/** Empty number fields become 0 so the server answers with its range message. */
export const fromDraft = (d: Draft): SettingsForm => ({
  spotify_client_id: d.spotify_client_id.trim(),
  output_dir: d.output_dir.trim(),
  cookies_file: d.cookies_file.trim() === '' ? null : d.cookies_file.trim(),
  max_workers: Number(d.max_workers) || 0,
  match_retry_days: Number(d.match_retry_days) || 0,
  youtube_premium: d.youtube_premium === 'true',
})

/** A failed save; fieldErrors maps each rejected field to its (already friendly) message. */
export class SettingsError extends Error {
  readonly fieldErrors: FieldErrors

  constructor(message: string, fieldErrors: FieldErrors = {}) {
    super(message)
    this.name = 'SettingsError'
    this.fieldErrors = fieldErrors
  }
}

const FIELDS: readonly string[] = ['spotify_client_id', 'output_dir', 'cookies_file', 'max_workers', 'match_retry_days', 'youtube_premium']

function isField(name: unknown): name is keyof SettingsForm {
  return typeof name === 'string' && FIELDS.includes(name)
}

/** FastAPI 422: detail = [{loc: ["body", field], msg}] -> {field: msg}. */
function fieldErrorsFrom(body: unknown): FieldErrors {
  const errors: FieldErrors = {}
  const detail = typeof body === 'object' && body !== null && 'detail' in body ? body.detail : null
  if (!Array.isArray(detail)) return errors
  for (const item of detail as unknown[]) {
    if (typeof item !== 'object' || item === null || !('loc' in item) || !('msg' in item)) continue
    const field = Array.isArray(item.loc) ? (item.loc as unknown[])[1] : undefined
    if (isField(field) && errors[field] === undefined) errors[field] = String(item.msg)
  }
  return errors
}

export const getSettings = (): Promise<Settings> => request<Settings>('/api/settings')

export async function saveSettings(form: SettingsForm): Promise<Settings> {
  const res = await fetch('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form),
  })
  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    // not JSON (e.g. the backend is not reachable through the dev proxy)
  }
  if (res.ok) return body as Settings
  const message = detailText(body) ?? `${res.status} ${res.statusText}`.trim()
  throw new SettingsError(message, res.status === 422 ? fieldErrorsFrom(body) : {})
}

export const updateYtDlp = (): Promise<{ output: string }> =>
  request<{ output: string }>('/api/tools/update-ytdlp', { method: 'POST' })

/** POST /api/tools/check-premium: does YouTube offer AAC 256k (format 141) with the saved cookies? */
export interface PremiumCheck {
  available: boolean
  message: string
  video_id: string
  audio_formats: string[]
  /** 141 unknown: yt-dlp skipped YouTube Music's web player (needs a PO token); not a cookies problem. */
  po_token_skipped: boolean
}

export const checkPremium = (): Promise<PremiumCheck> =>
  request<PremiumCheck>('/api/tools/check-premium', { method: 'POST' })

/** The startup pop-up's answers, which pick the page the app shows. */
export interface Profile {
  spotify_premium: boolean
  youtube_premium_account: boolean
}

export const saveProfile = (profile: Profile): Promise<Settings> =>
  request<Settings>('/api/profile', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(profile),
  })

/** Short name of the page for a profile, shown in the header. */
export function profileName(p: Profile): string {
  const yt = p.youtube_premium_account ? 'YouTube Premium' : 'YouTube free'
  return p.spotify_premium ? `Spotify + ${yt}` : `${yt} only`
}

/** Both questions answered, or null while the pop-up still has to ask. */
export function answeredProfile(s: Settings): Profile | null {
  if (s.spotify_premium === null || s.youtube_premium_account === null) return null
  return { spotify_premium: s.spotify_premium, youtube_premium_account: s.youtube_premium_account }
}
