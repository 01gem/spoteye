import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage, getHealth } from './api'
import HealthBanner from './components/HealthBanner'
import JobHistory from './components/JobHistory'
import JobView from './components/JobView'
import LinkForm from './components/LinkForm'
import ProfileDialog from './components/ProfileDialog'
import SettingsPanel from './components/SettingsPanel'
import SetupCard from './components/SetupCard'
import TrackPreview from './components/TrackPreview'
import YouTubePremiumCard from './components/YouTubePremiumCard'
import { useJobHash } from './hooks/useJobHash'
import { answeredProfile, getSettings, profileName } from './settingsApi'
import type { Settings } from './settingsApi'
import type { Health, Resolved } from './types'

export default function App() {
  const [preview, setPreview] = useState<Resolved | null>(null)
  const [selectedId, setSelectedId] = useJobHash()
  const [historyKey, setHistoryKey] = useState(0)
  const [health, setHealth] = useState<Health | null>(null)
  const [settings, setSettings] = useState<Settings | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [changingProfile, setChangingProfile] = useState(false)
  const gear = useRef<HTMLButtonElement>(null)

  /** One fetch of health + settings, shared by the banner, setup card and settings panel. */
  const refreshNow = useCallback(() => {
    Promise.all([getHealth(), getSettings()])
      .then(([h, s]) => {
        setHealth(h)
        setSettings(s)
        setLoadError(null)
      })
      .catch((e: unknown) => setLoadError(errorMessage(e)))
  }, [])

  useEffect(refreshNow, [refreshNow])

  const closeSettings = useCallback(() => {
    setSettingsOpen(false)
    gear.current?.focus()
  }, [])

  const refreshHistory = useCallback(() => setHistoryKey((k) => k + 1), [])
  const onCreated = useCallback(
    (jobId: number) => {
      setSelectedId(jobId)
      refreshHistory()
    },
    [refreshHistory],
  )

  const onDeleted = useCallback(
    (jobId: number) => {
      setSelectedId((current) => (current === jobId ? null : current))
      refreshHistory()
    },
    [refreshHistory],
  )

  // The startup pop-up's answers pick the page: Spotify parts only with Spotify Premium, the
  // YouTube Premium setup only for Premium subscribers.
  const profile = settings ? answeredProfile(settings) : null
  const askProfile = settings !== null && (profile === null || changingProfile)
  const spotify = profile?.spotify_premium === true
  const youtubePremium = profile?.youtube_premium_account === true

  const onProfileSaved = useCallback(
    (saved: Settings) => {
      setSettings(saved)
      setChangingProfile(false)
      setSettingsOpen(false)
      refreshNow()
    },
    [refreshNow],
  )
  const changeProfile = useCallback(() => {
    setSettingsOpen(false)
    setChangingProfile(true)
  }, [])
  const cancelProfile = useCallback(() => setChangingProfile(false), [])

  const setupVisible =
    spotify &&
    settings !== null &&
    health !== null &&
    (settings.spotify_client_id === '' || health.spotify_auth === 'missing')

  return (
    <>
      {/* inert: while the questions are open, the page behind can't be clicked or tabbed to */}
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-6" inert={askProfile}>
        <header className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
              <h1 className="text-2xl font-bold tracking-tight">
                Spot<span className="text-green-500">eye</span>
              </h1>
              {profile && (
                <p className="flex items-center gap-2 text-xs">
                  <span className="rounded-full border border-zinc-700 bg-zinc-800/60 px-2.5 py-0.5 text-zinc-300">
                    {profileName(profile)}
                  </span>
                  <button
                    type="button"
                    onClick={changeProfile}
                    className="text-sky-400 underline-offset-2 hover:underline"
                  >
                    Change
                  </button>
                </p>
              )}
            </div>
            <button
              ref={gear}
              type="button"
              aria-label="Settings"
              title="Settings"
              disabled={settings === null || health === null}
              onClick={() => setSettingsOpen(true)}
              className="rounded-md p-2 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100 disabled:opacity-40"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                className="h-5 w-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
              </svg>
            </button>
          </div>
          {setupVisible && <SetupCard settings={settings} health={health} onRefresh={refreshNow} />}
          {youtubePremium && settings && <YouTubePremiumCard settings={settings} onRefresh={refreshNow} />}
          <HealthBanner
            health={health}
            error={loadError}
            spotify={spotify}
            hideMissingSignIn={setupVisible}
            onRefresh={refreshNow}
          />
        </header>
        <main className="grid gap-6 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
          <div className="space-y-6">
            <LinkForm
              spotify={spotify}
              premiumActive={settings?.youtube_premium === true}
              onPreview={setPreview}
              onCreated={onCreated}
              onChangeProfile={changeProfile}
            />
            {preview && <TrackPreview resolved={preview} />}
            <JobHistory
              selectedId={selectedId}
              onSelect={setSelectedId}
              onDeleted={onDeleted}
              refreshKey={historyKey}
            />
          </div>
          <div className="min-w-0">
            {selectedId === null ? (
              <p className="rounded-lg border border-dashed border-zinc-800 p-10 text-center text-sm text-zinc-500">
                Paste a link and press Download, or pick a job from the history.
              </p>
            ) : (
              <JobView key={selectedId} jobId={selectedId} onStatusChange={refreshHistory} />
            )}
          </div>
        </main>
        {settingsOpen && settings && health && (
          <SettingsPanel
            settings={settings}
            health={health}
            spotify={spotify}
            youtubePremium={youtubePremium}
            onClose={closeSettings}
            onRefresh={refreshNow}
            onChangeProfile={changeProfile}
          />
        )}
      </div>
      {askProfile && <ProfileDialog current={profile} onSaved={onProfileSaved} onCancel={cancelProfile} />}
    </>
  )
}
