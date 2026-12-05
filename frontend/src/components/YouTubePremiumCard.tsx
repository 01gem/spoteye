import { useId, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { errorMessage } from '../api'
import { SettingsError, checkPremium, saveSettings, toForm } from '../settingsApi'
import type { PremiumCheck, Settings } from '../settingsApi'

const MEMBERSHIPS_URL = 'https://www.youtube.com/paid_memberships'
const YTDLP_COOKIES_URL = 'https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies'

interface Props {
  settings: Settings
  onRefresh: () => void
}

/** "Copy as path" in Explorer wraps the path in quotes. */
const cleanPath = (text: string): string => text.trim().replace(/^"(.*)"$/, '$1').trim()

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-zinc-800 text-xs font-bold text-zinc-300">
        {n}
      </span>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="font-medium text-zinc-100">{title}</p>
        <div className="space-y-1 text-zinc-400">{children}</div>
      </div>
    </li>
  )
}

const Key = ({ children }: { children: ReactNode }) => (
  <kbd className="rounded border border-zinc-700 bg-black/40 px-1 font-mono text-[11px] text-zinc-200">{children}</kbd>
)

function Instructions() {
  return (
    <ol className="space-y-4">
      <Step n={1} title="Check that your subscription is active">
        <p>
          Signed in to your Google account, open{' '}
          <a href={MEMBERSHIPS_URL} target="_blank" rel="noreferrer" className="text-sky-400 underline">
            youtube.com/paid_memberships
          </a>
          . It should list <strong>YouTube Premium</strong> or <strong>YouTube Music Premium</strong>. Family and
          student plans count; YouTube Music Premium alone is enough.
        </p>
      </Step>
      <Step n={2} title="Install a cookies.txt exporter">
        <ul className="list-disc space-y-1 pl-4">
          <li>
            <strong>Chrome or Edge:</strong> the extension <em>Get cookies.txt LOCALLY</em>. Then open{' '}
            <em>Extensions → Details</em> and turn on <em>Allow in Incognito</em> (Edge: <em>Allow in InPrivate</em>).
          </li>
          <li>
            <strong>Firefox:</strong> the add-on <em>cookies.txt</em>. Then open <em>Add-ons → cookies.txt</em> and set{' '}
            <em>Run in Private Windows</em> to <em>Allow</em>.
          </li>
        </ul>
        <p>It must save the Netscape format (the default for both).</p>
      </Step>
      <Step n={3} title="Sign in to YouTube Music in a private window">
        <p>
          Open a private window (Chrome/Edge <Key>Ctrl</Key>+<Key>Shift</Key>+<Key>N</Key>, Firefox{' '}
          <Key>Ctrl</Key>+<Key>Shift</Key>+<Key>P</Key>), go to <strong>music.youtube.com</strong> and sign in with your
          Premium account only.
        </p>
        <p>
          Check the logo at the top left says <strong>Premium</strong>. If it doesn't, you're signed in with the
          wrong account (or a brand channel): switch account before going on.
        </p>
      </Step>
      <Step n={4} title="Export the cookies">
        <p>
          On the music.youtube.com tab, click the extension and export the cookies for this site. You get a file such as{' '}
          <code className="font-mono text-zinc-300">music.youtube.com_cookies.txt</code> or{' '}
          <code className="font-mono text-zinc-300">cookies.txt</code> in Downloads.
        </p>
      </Step>
      <Step n={5} title="Close the private window right away">
        <p>
          Don't sign out (that cancels the exported cookies) and don't keep YouTube open in that window: YouTube renews
          the cookies of open tabs, and the exported copy would stop working. Closing the private window keeps it
          valid. Background:{' '}
          <a href={YTDLP_COOKIES_URL} target="_blank" rel="noreferrer" className="text-sky-400 underline">
            yt-dlp's guide to exporting YouTube cookies
          </a>
          .
        </p>
      </Step>
      <Step n={6} title="Move the file somewhere permanent and keep it private">
        <p>
          For example <code className="font-mono text-zinc-300">D:\Music\Spoteye\youtube-cookies.txt</code>. Treat it like
          a password: anyone with this file can use your Google account. Never share or upload it.
        </p>
      </Step>
      <Step n={7} title="Paste its path below and click Save and check">
        <p>
          In File Explorer, <Key>Shift</Key>+right-click the file → <em>Copy as path</em>, then paste it here (the
          quotes are removed for you). Spoteye asks YouTube whether AAC 256 kbps (format 141) is offered with these
          cookies; nothing is downloaded. Premium is switched on only if the check passes.
        </p>
      </Step>
    </ol>
  )
}

function Troubleshooting() {
  return (
    <ul className="list-disc space-y-1 pl-4 text-zinc-300">
      <li>The cookies must come from the Premium account: check the Premium logo on music.youtube.com (step 3).</li>
      <li>Sign in with only that one account in the private window, then export again (steps 3 to 5).</li>
      <li>Close the private window straight after exporting; an open YouTube tab makes the file stop working.</li>
      <li>Signing out of that session, or changing your Google password, cancels the cookies: export them again.</li>
      <li>Running the Windows release? Update yt-dlp under Settings, then check again.</li>
    </ul>
  )
}

type Outcome = { kind: 'ok' | 'missing'; check: PremiumCheck } | null

/** Setup guide for YouTube (Music) Premium: cookies file -> check format 141 -> Premium on. */
export default function YouTubePremiumCard({ settings, onRefresh }: Props) {
  const id = useId()
  const active = settings.youtube_premium
  const [open, setOpen] = useState(!active)
  const [path, setPath] = useState(settings.cookies_file ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [outcome, setOutcome] = useState<Outcome>(null)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const cookies = cleanPath(path)
    setPath(cookies)
    setBusy(true)
    setError(null)
    setOutcome(null)
    try {
      // Premium stays off until YouTube really offers AAC 256k with these cookies.
      const saved = await saveSettings({ ...toForm(settings), cookies_file: cookies, youtube_premium: false })
      const check = await checkPremium()
      if (check.available) await saveSettings({ ...toForm(saved), youtube_premium: true })
      setOutcome({ kind: check.available ? 'ok' : 'missing', check })
      onRefresh()
    } catch (e: unknown) {
      setError(e instanceof SettingsError ? (e.fieldErrors.cookies_file ?? e.message) : errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  if (!active && !open) {
    return (
      <section className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-2.5 text-sm">
        <span className="font-medium text-amber-200">YouTube Premium isn't set up yet</span>
        <span className="text-zinc-400">AAC 256k is re-encoded from the free stream until it is.</span>
        <button type="button" onClick={() => setOpen(true)} className="ml-auto text-xs text-sky-400 underline">
          Set it up
        </button>
      </section>
    )
  }

  if (active && !open) {
    return (
      <section className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-green-500/30 bg-green-500/5 px-4 py-2.5 text-sm">
        <span className="font-medium text-green-300">YouTube Premium active</span>
        <span className="text-zinc-400">AAC 256 kbps is downloaded as is, not re-encoded.</span>
        <button type="button" onClick={() => setOpen(true)} className="ml-auto text-xs text-sky-400 underline">
          Setup steps / check again
        </button>
      </section>
    )
  }

  return (
    <section
      aria-labelledby={`${id}-title`}
      className="space-y-4 rounded-lg border border-red-500/30 bg-red-500/5 p-4 text-sm text-zinc-300"
    >
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1 space-y-1">
          <h2 id={`${id}-title`} className="text-base font-semibold text-zinc-100">
            Set up YouTube Music Premium
          </h2>
          <p className="text-zinc-400">
            YouTube serves AAC 256 kbps only to Premium accounts. Spoteye uses your account through a cookies file from
            your browser. Takes about 5 minutes.
          </p>
        </div>
        <button type="button" onClick={() => setOpen(false)} className="shrink-0 text-xs text-sky-400 underline">
          {active ? 'Hide' : 'Hide for now'}
        </button>
      </div>
      <Instructions />
      <form onSubmit={(e) => void onSubmit(e)} className="space-y-2">
        <label htmlFor={`${id}-path`} className="block font-medium text-zinc-100">
          Cookies file
        </label>
        <div className="flex flex-wrap items-start gap-2">
          <input
            id={`${id}-path`}
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="D:\Music\Spoteye\youtube-cookies.txt"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={error !== null}
            aria-describedby={error ? `${id}-error` : undefined}
            className="min-w-0 flex-1 rounded-md border border-zinc-700 bg-zinc-950 px-3 py-1.5 font-mono text-sm placeholder:text-zinc-600"
          />
          <button
            type="submit"
            disabled={busy || cleanPath(path) === ''}
            className="rounded-md bg-red-600 px-3 py-1.5 font-medium text-white hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? 'Checking…' : 'Save and check'}
          </button>
        </div>
        {error && (
          <p id={`${id}-error`} role="alert" className="text-red-400">
            {error}
          </p>
        )}
      </form>
      {outcome?.kind === 'ok' && (
        <p role="status" className="text-green-400">
          Premium works: AAC 256 kbps is offered with these cookies, and the Premium option is now on.
        </p>
      )}
      {outcome?.kind === 'missing' && (
        <div role="status" className="space-y-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3">
          {outcome.check.po_token_skipped || outcome.check.audio_formats.length === 0 ? (
            // Not a cookies problem: the server explains what is in the way.
            <p className="text-amber-200">{outcome.check.message} Premium stays off for now.</p>
          ) : (
            <p className="text-amber-200">
              The cookies file was saved, but YouTube didn't offer AAC 256 kbps with it, so Premium stays off. Downloads
              still work with the free stream (AAC 256k files are marked upscaled).
            </p>
          )}
          {outcome.check.audio_formats.length > 0 && (
            <p className="font-mono text-[11px] text-zinc-500">Offered: {outcome.check.audio_formats.join(', ')}</p>
          )}
          {!outcome.check.po_token_skipped && outcome.check.audio_formats.length > 0 && <Troubleshooting />}
        </div>
      )}
    </section>
  )
}
