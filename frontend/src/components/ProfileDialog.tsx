import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage } from '../api'
import { saveProfile } from '../settingsApi'
import type { Profile, Settings } from '../settingsApi'

interface Question {
  key: keyof Profile
  title: string
  why: string
}

const QUESTIONS: readonly Question[] = [
  {
    key: 'spotify_premium',
    title: 'Do you have Spotify Premium?',
    why: 'Spotify only gives the developer app Spoteye needs to Premium accounts. Without it you can still download YouTube links.',
  },
  {
    key: 'youtube_premium_account',
    title: 'Do you have YouTube Premium or YouTube Music Premium?',
    why: 'Premium unlocks true AAC 256 kbps. Without it, downloads use the free stream (Opus ~130-160 kbps).',
  },
]

interface Props {
  /** The saved answers when changing them; null on first launch (the dialog can't be skipped). */
  current: Profile | null
  onSaved: (settings: Settings) => void
  onCancel: () => void
}

type Draft = Partial<Profile>

/** Startup pop-up: two yes/no questions that pick the page the app shows. */
export default function ProfileDialog({ current, onSaved, onCancel }: Props) {
  const id = useId()
  const first = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<Draft>(current ?? {})
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const complete = draft.spotify_premium !== undefined && draft.youtube_premium_account !== undefined

  useEffect(() => {
    first.current?.focus()
    if (current === null) return undefined
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [current, onCancel])

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (draft.spotify_premium === undefined || draft.youtube_premium_account === undefined) return
    setSaving(true)
    setError(null)
    try {
      onSaved(
        await saveProfile({
          spotify_premium: draft.spotify_premium,
          youtube_premium_account: draft.youtube_premium_account,
        }),
      )
    } catch (e: unknown) {
      setError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4">
      <form
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-title`}
        onSubmit={(e) => void onSubmit(e)}
        className="w-full max-w-lg space-y-5 rounded-xl border border-zinc-700 bg-zinc-900 p-5 shadow-2xl"
      >
        <div className="space-y-1">
          <h2 id={`${id}-title`} className="text-lg font-semibold text-zinc-100">
            {current ? 'Change your answers' : 'Welcome to Spoteye'}
          </h2>
          <p className="text-sm text-zinc-400">Two quick questions so Spoteye shows only what works for you.</p>
        </div>
        {QUESTIONS.map((q, qi) => (
          <fieldset key={q.key} className="space-y-2">
            <legend className="text-sm font-medium text-zinc-100">{q.title}</legend>
            <p className="text-xs text-zinc-500">{q.why}</p>
            <div className="flex gap-2 pt-1">
              {[true, false].map((value) => {
                const checked = draft[q.key] === value
                return (
                  <label
                    key={String(value)}
                    className={`flex flex-1 cursor-pointer items-center justify-center rounded-md border px-3 py-2 text-sm font-medium has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-sky-500 ${
                      checked
                        ? 'border-green-500 bg-green-500/15 text-green-200'
                        : 'border-zinc-700 text-zinc-300 hover:bg-zinc-800'
                    }`}
                  >
                    <input
                      ref={qi === 0 && value ? first : undefined}
                      type="radio"
                      name={`${id}-${q.key}`}
                      checked={checked}
                      onChange={() => setDraft((d) => ({ ...d, [q.key]: value }))}
                      className="sr-only"
                    />
                    {value ? 'Yes' : 'No'}
                  </label>
                )
              })}
            </div>
          </fieldset>
        ))}
        {error && (
          <p role="alert" className="text-sm text-red-400">
            {error}
          </p>
        )}
        <div className="flex items-center gap-2">
          <button
            type="submit"
            disabled={!complete || saving}
            className="rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {saving ? 'Saving…' : 'Continue'}
          </button>
          {current && (
            <button
              type="button"
              onClick={onCancel}
              className="rounded-md border border-zinc-700 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-800"
            >
              Cancel
            </button>
          )}
          {!complete && <span className="text-xs text-zinc-500">Answer both to continue.</span>}
        </div>
      </form>
    </div>
  )
}
