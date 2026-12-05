import { useEffect, useId, useState } from 'react'
import type { FormEvent } from 'react'
import { createJob, errorMessage, getPresets, resolve } from '../api'
import type { Preset, Resolved } from '../types'
import { checkYouTubeLink } from '../youtube'

const URL_RE = /open\.spotify\.com\/(?:intl-[a-z]{2,3}(?:[-_][a-z]{2,4})?\/)?(track|playlist|album)\//i
const URI_RE = /^spotify:(track|playlist|album):/i

const NO_SPOTIFY = 'Spotify links need Spotify Premium. Paste a YouTube playlist or video link instead.'

/** Client-side check; returns an error message or null when the link looks usable. */
function checkLink(url: string, spotify: boolean): string | null {
  const youtube = checkYouTubeLink(url)
  if (youtube !== null) return youtube || null
  const match = URL_RE.exec(url) ?? URI_RE.exec(url.trim())
  if (!spotify) return match ? NO_SPOTIFY : 'Paste a YouTube playlist or video link.'
  if (!match) return 'Paste a Spotify track or playlist link, or a YouTube playlist or video link.'
  if (match[1].toLowerCase() === 'album') return "Album links aren't supported yet."
  return null
}

/** Honest AAC 256k label: true 256k only while YouTube Premium is active. */
function presetLabel(preset: Preset, premiumActive: boolean): string {
  if (preset.value !== 'aac256') return preset.label
  return premiumActive ? 'AAC 256k (true 256k, Premium)' : 'AAC 256k (re-encoded, marked upscaled)'
}

interface Props {
  /** Spotify Premium page: Spotify links and review matches; otherwise YouTube links only. */
  spotify: boolean
  /** YouTube Premium is set up and checked (AAC 256k comes straight from YouTube). */
  premiumActive: boolean
  onPreview: (resolved: Resolved) => void
  onCreated: (jobId: number) => void
  onChangeProfile: () => void
}

const buttonBase =
  'rounded-md px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50'

export default function LinkForm({ spotify, premiumActive, onPreview, onCreated, onChangeProfile }: Props) {
  const id = useId()
  const [url, setUrl] = useState('')
  const [presets, setPresets] = useState<Preset[]>([])
  const [preset, setPreset] = useState('best')
  const [acceptReview, setAcceptReview] = useState(false)
  const [busy, setBusy] = useState(false)
  // An error belongs to the page it was shown on: after the answers change it no longer applies.
  const [errorState, setErrorState] = useState<{ text: string; spotify: boolean } | null>(null)
  const error = errorState?.spotify === spotify ? errorState.text : null
  const setError = (text: string | null) => setErrorState(text === null ? null : { text, spotify })

  useEffect(() => {
    getPresets()
      .then(setPresets)
      .catch((e: unknown) => setErrorState({ text: errorMessage(e), spotify }))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps -- load the presets once

  async function run(action: () => Promise<void>) {
    const problem = checkLink(url, spotify)
    setError(problem)
    if (problem) return
    setBusy(true)
    try {
      await action()
    } catch (e: unknown) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const preview = () => run(async () => onPreview(await resolve(url.trim())))
  const download = () =>
    run(async () => onCreated((await createJob(url.trim(), preset, spotify && acceptReview)).job_id))

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void preview()
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3 rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
      <div className="space-y-1">
        <label htmlFor={`${id}-url`} className="block text-sm font-medium text-zinc-300">
          {spotify ? 'Spotify or YouTube link' : 'YouTube playlist or video link'}
        </label>
        <input
          id={`${id}-url`}
          type="text"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder={
            spotify ? 'open.spotify.com/playlist/… or youtube.com/playlist?list=…' : 'https://www.youtube.com/playlist?list=…'
          }
          aria-invalid={error !== null}
          aria-describedby={error ? `${id}-error` : undefined}
          className="w-full rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm placeholder:text-zinc-600"
        />
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <div className="space-y-1">
          <label htmlFor={`${id}-preset`} className="block text-sm font-medium text-zinc-300">
            Format
          </label>
          <select
            id={`${id}-preset`}
            value={preset}
            onChange={(e) => setPreset(e.target.value)}
            className="rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm"
          >
            {presets.map((p) => (
              <option key={p.value} value={p.value}>
                {presetLabel(p, premiumActive)}
              </option>
            ))}
          </select>
        </div>
        {spotify && (
          <label className="flex items-center gap-2 pb-2 text-sm text-zinc-300">
            <input
              type="checkbox"
              checked={acceptReview}
              onChange={(e) => setAcceptReview(e.target.checked)}
              className="h-4 w-4 accent-sky-500"
            />
            Accept review matches
          </label>
        )}
      </div>
      {error && (
        <p id={`${id}-error`} role="alert" className="text-sm text-red-400">
          {error}
          {error === NO_SPOTIFY && (
            <>
              {' '}
              <button type="button" onClick={onChangeProfile} className="text-sky-400 underline">
                I have Spotify Premium
              </button>
            </>
          )}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className={`${buttonBase} bg-zinc-800 hover:bg-zinc-700`}>
          Preview
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void download()}
          className={`${buttonBase} bg-green-600 text-white hover:bg-green-500`}
        >
          {busy ? 'Working…' : 'Download'}
        </button>
      </div>
    </form>
  )
}
