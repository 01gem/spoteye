import { useState } from 'react'
import { errorMessage } from '../api'
import { checkPremium } from '../settingsApi'
import type { PremiumCheck } from '../settingsApi'

/** "Check Premium": asks YouTube (no download) whether the saved cookies get AAC 256k. */
export default function PremiumSection({ cookiesSaved }: { cookiesSaved: boolean }) {
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<PremiumCheck | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function check() {
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      setResult(await checkPremium())
    } catch (e: unknown) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-2">
      <h3 className="text-sm font-semibold text-zinc-200">YouTube Premium</h3>
      <p className="text-xs text-zinc-400">
        Checks the saved cookies file against a song you already matched. Nothing is downloaded.
      </p>
      <button
        type="button"
        onClick={() => void check()}
        disabled={busy || !cookiesSaved}
        title={cookiesSaved ? undefined : 'Save a cookies file first'}
        className="rounded-md border border-zinc-700 px-3 py-1.5 text-sm text-zinc-200 hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {busy ? 'Checking…' : 'Check Premium'}
      </button>
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}
      {result && (
        <div role="status" className="space-y-1">
          <p className={`text-sm ${result.available ? 'text-green-400' : 'text-amber-300'}`}>{result.message}</p>
          {result.audio_formats.length > 0 && (
            <p className="font-mono text-[11px] text-zinc-500">Offered: {result.audio_formats.join(', ')}</p>
          )}
        </div>
      )}
    </section>
  )
}
