# Spoteye setup guide

Spoteye turns a Spotify track or playlist link into tagged audio files. Spotify provides the track
list and tags; the audio comes from YouTube Music. This guide covers the Windows release
(Part 1) and running from source for development (Part 2).

---

## Part 1: Windows release

### Requirements

| Requirement | Details |
| --- | --- |
| Windows | Windows 10 or 11, 64-bit |
| Disk space | About 0.5 GB for the app, plus room for your music |
| Spotify account | **Premium** is required by Spotify for developer apps |
| Spotify developer app | Free; you create it once (step 3). Or use someone else's app if they add you (see the note in step 3) |
| Internet + a web browser | Spoteye runs in your browser at `http://127.0.0.1:8000` |
| Optional: YouTube cookies | Only if downloads hit YouTube "bot check" errors (see Troubleshooting) |

You do **not** need Python, Node, FFmpeg or anything else: FFmpeg, Deno and yt-dlp are bundled.

### 1. Download and check the zip

1. Download `Spoteye-<version>-win64.zip` (and the `.sha256` file) from the GitHub release.
2. Optional, to check that the download is intact, in PowerShell:

   ```powershell
   Get-FileHash .\Spoteye-1.0.0-win64.zip -Algorithm SHA256
   ```

   The hash must match the one in the release notes / the `.sha256` file.

### 2. Unzip and start

1. Unzip to a folder you can write to, for example `%LOCALAPPDATA%\Programs\Spoteye`.
   Do **not** use `C:\Program Files`: the built-in yt-dlp updater needs to write to the app folder.
2. Double-click `Spoteye.exe`.
   - Windows SmartScreen may say it protected your PC: click **More info** -> **Run anyway**.
   - A console window opens (that is the app running) and your browser opens Spoteye.
   - To quit, close the console window.

### 3. Create your Spotify app (one time)

1. Go to <https://developer.spotify.com/dashboard> and log in with your Spotify **Premium** account.
2. Click **Create app** and fill in:
   - **App name / description:** anything, e.g. "Spoteye".
   - **Redirect URI:** exactly `http://127.0.0.1:8765/callback` (click **Add**).
   - **APIs used:** tick **Web API**.
   - Accept the terms and click **Save**.
3. Open the app's **Settings** and copy the **Client ID** (32 characters, letters a-f and digits).

> **Using a friend's app instead:** a Spotify developer app allows up to 5 users. The app owner can add
> your Spotify e-mail under **User Management** in their dashboard. If their Client ID is built into
> your copy of Spoteye, skip to step 5.

### 4. Enter the Client ID

In Spoteye's **setup card** (top of the page), paste the Client ID and click **Save**.
You can change it later under **Settings** (gear icon).

### 5. Sign in to Spotify

Click **Sign in with Spotify**, approve in the browser tab that opens, and come back to Spoteye.
The setup card disappears when you're signed in.

Spotify signs you out **6 months** after you sign in. Spoteye warns you 2 weeks before; click
**Sign in with Spotify** again when it does.

### 6. Download something

1. Paste a Spotify track or playlist link and click **Preview** to see the tracks and the folder they
   will go to.
2. Pick a quality preset and click **Download**. Progress updates live.
3. Click **Open folder** when it finishes.

| Preset | Result |
| --- | --- |
| `best` (recommended) | The original YouTube Music stream, no re-encoding (Opus ~130-160 kbps, `.opus`) |
| `aac256` | `.m4a` AAC 256 kbps (true 256k only with the YouTube Premium option, see below) |
| `mp3-320` | `.mp3` for old players/cars; not better quality than `best` |
| `mp3-v0` | `.mp3`, smaller than 320 with the same audible quality |

**Playlists:** Spotify only lets apps read playlists you **own or collaborate on**. For anyone else's
playlist, in Spotify use **Add to other playlist -> New playlist**, then paste the link of your copy.
This also applies to Spotify-made playlists (Discover Weekly, Daily Mix, "This Is ...").

**YouTube playlists:** paste a `youtube.com/playlist?list=…` or `music.youtube.com/playlist?list=…`
link (or a single video link). No Spotify sign-in is needed. Public and unlisted playlists work;
private ones don't. Deleted or private videos in the playlist are listed in `_missing.txt`.

**First launch questions:** Spoteye opens with two yes/no questions, *Do you have Spotify Premium?*
and *Do you have YouTube Premium or YouTube Music Premium?* Your answers pick the page you get:

| Spotify Premium | YouTube Premium | Page |
| --- | --- | --- |
| Yes | Yes | Spotify setup + YouTube Premium setup; Spotify and YouTube links |
| Yes | No | Spotify setup; AAC 256k is re-encoded and marked upscaled |
| No | Yes | YouTube links only + YouTube Premium setup |
| No | No | YouTube links only, nothing to set up |

Change them any time with **Change** next to the page name, or **Settings -> Change my answers**.
They are saved in `.env` as `SPOTIFY_PREMIUM` and `YOUTUBE_PREMIUM_ACCOUNT`.

### YouTube Music Premium setup (true AAC 256k)

YouTube serves AAC 256 kbps (format 141) only to **YouTube Premium** or **YouTube Music Premium**
accounts (family and student plans count). Spoteye uses your account through a `cookies.txt` file
exported from your browser. If you answered *Yes* to YouTube Premium, the app shows these steps in a
card with a **Save and check** button:

1. **Check your subscription.** Signed in to Google, open <https://www.youtube.com/paid_memberships>.
   It should list YouTube Premium or YouTube Music Premium.
2. **Install a cookies.txt exporter** that saves the Netscape format:
   - Chrome / Edge: *Get cookies.txt LOCALLY*, then *Extensions -> Details -> Allow in Incognito*
     (Edge: *Allow in InPrivate*).
   - Firefox: *cookies.txt*, then *Add-ons -> cookies.txt -> Run in Private Windows: Allow*.
3. **Sign in in a private window.** Chrome/Edge `Ctrl+Shift+N`, Firefox `Ctrl+Shift+P`. Go to
   **music.youtube.com** and sign in with the Premium account only. The logo at the top left must
   say **Premium**; if not, switch to the right account (not a brand channel).
4. **Export the cookies** from the music.youtube.com tab with the extension. You get
   `music.youtube.com_cookies.txt` or `cookies.txt` in Downloads.
5. **Close the private window right away.** Don't sign out (that cancels the cookies) and don't keep
   YouTube open in it: YouTube renews the cookies of open tabs and the exported copy would stop
   working. See [yt-dlp's guide](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies).
6. **Move the file somewhere permanent**, for example `D:\Music\Spoteye\youtube-cookies.txt`, and
   keep it private: anyone with it can use your Google account. Never share or upload it.
7. **Paste its path** (File Explorer: `Shift`+right-click -> *Copy as path*; the quotes are removed)
   and click **Save and check**. Spoteye asks YouTube whether format 141 is offered with these
   cookies, without downloading anything, and turns the Premium option on only if it is.

**If the check says YouTube offered no audio, only preview images** (or downloads fail with
*Requested format is not available* once a cookies file is set): with account cookies yt-dlp uses
YouTube's web clients, which need a JavaScript challenge solved by Deno plus yt-dlp's solver
scripts. From source, install them into the backend venv and restart the server:
`pip install -U yt-dlp-ejs`. The Windows release has them built into `yt-dlp.exe`; use
**Update yt-dlp** in Settings there.

**If the check says AAC 256k isn't offered:** the cookies aren't from the Premium account, more than
one account was signed in, the private window stayed open, or the session was signed out (or your
Google password changed). Export again from step 3. In the Windows release, also update yt-dlp under
Settings. Downloads keep working meanwhile with the free stream (`aac256` marked *upscaled*).

**Later:** if finished tracks show *Premium stream not received*, the cookies have expired; export
them again (steps 3-7). Ordinary YouTube videos (not songs) never have format 141, even with
Premium.

**Missing tracks:** for tracks marked *not found* or *review*, use **Pick match** to choose the right
YouTube Music song (or paste a YouTube link), or **Attach file** to add a file you got elsewhere.
Each playlist folder also gets a `_missing.txt` and a `.m3u8` playlist file.

### Where things are

| What | Where |
| --- | --- |
| Your music | `%USERPROFILE%\Music\Spoteye` (change it in Settings) |
| Settings, sign-in, history, logs | `%LOCALAPPDATA%\Spoteye` (`logs\spoteye.log` for troubleshooting) |
| Bundled tools | `bin\` in the app folder (`ffmpeg.exe`, `deno.exe`, `yt-dlp.exe`) |

### Updating and uninstalling

- **Downloads suddenly fail:** Settings -> **Update yt-dlp** (YouTube changes often; this usually fixes it).
- **New Spoteye version:** close Spoteye, delete the old app folder, unzip the new one in its place.
  Your settings, sign-in and history stay in `%LOCALAPPDATA%\Spoteye`.
- **Uninstall:** delete the app folder and `%LOCALAPPDATA%\Spoteye`. Your music folder is untouched.

### Troubleshooting

| Message or problem | Fix |
| --- | --- |
| "Set a Spotify Client ID in Settings first" | Do steps 3-4 |
| Sign-in page says the redirect URI is invalid | The Redirect URI in your Spotify app must be exactly `http://127.0.0.1:8765/callback` |
| "Spotify only returns tracks for playlists you own…" | Copy the playlist to your library (see Playlists above). Using someone else's Spotify app? Ask them to add you under **User Management** |
| "Spotify sign-in expired" | Click **Sign in with Spotify** |
| "Can't reach Spotify" | Check your internet connection, then retry (your sign-in is still fine). A job that stopped for this: **Resume** it |
| "Spotify is rate-limiting requests" | Wait a minute and try again |
| "Spotify error 404" | The track or playlist was deleted or the link is wrong |
| "That YouTube Music upload is unavailable" | Use **Pick match** to choose another upload |
| "YouTube bot check" | Export `cookies.txt` (Netscape format) from a browser where you're logged in to YouTube, then set it under Settings -> Cookies file. See [yt-dlp's cookie FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp) |
| "YouTube refused the download (403)" | Settings -> Update yt-dlp |
| "Spoteye is already running" | It opened the existing window's page; use that one |
| Nothing opens / the console closes at once | Check `%LOCALAPPDATA%\Spoteye\logs\spoteye.log` |

---

## Part 2: running from source (developers)

### Requirements

| Tool | Version | Install |
| --- | --- | --- |
| Python | 3.12 or newer (developed on 3.14) | `winget install Python.Python.3.14` |
| Node.js | 20 or newer | `winget install OpenJS.NodeJS.LTS` |
| FFmpeg | any recent build with libmp3lame + libopus | `winget install Gyan.FFmpeg` |
| Deno | 2.x (yt-dlp needs it for YouTube) | `winget install DenoLand.Deno` |
| Git | any | `winget install Git.Git` |
| Spotify app | as in Part 1, step 3 | |

### Install

```powershell
git clone https://github.com/01gem/spoteye.git
cd spoteye\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env      # then edit .env
npm --prefix ..\frontend ci
```

`.env` keys (in `backend\.env`; all except the Client ID are optional):

| Key | Default | Meaning |
| --- | --- | --- |
| `SPOTIFY_CLIENT_ID` | (none) | Your Spotify app's Client ID |
| `SPOTIFY_REDIRECT_URI` | `http://127.0.0.1:8765/callback` | Must match the Spotify app |
| `OUTPUT_DIR` | `D:\Music\Spoteye` | Where music is saved |
| `COOKIES_FILE` | (none) | Path to a YouTube `cookies.txt` |
| `YOUTUBE_PREMIUM` | `false` | `true` if the cookies come from a YouTube (Music) Premium account: asks for AAC 256k |
| `SPOTIFY_PREMIUM` | (empty) | First-launch answer `yes` / `no`; `no` = YouTube links only. Empty asks again |
| `YOUTUBE_PREMIUM_ACCOUNT` | (empty) | First-launch answer `yes` / `no`; `yes` shows the YouTube Premium setup. Empty asks again |
| `DB_PATH` | `backend\spoteye.db` | Job history database |
| `MAX_WORKERS` | `3` | Parallel downloads (1-8) |
| `MATCH_RETRY_DAYS` | `14` | Retry "not found" matches after this many days |

### Run

```powershell
python cli.py login              # first time: Spotify sign-in in the browser
cd ..; .\start.ps1               # builds the UI if needed, serves on http://127.0.0.1:8000
```

Dev mode with hot reload, in two terminals:

```powershell
# backend (venv active)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# frontend
npm --prefix frontend run dev    # http://localhost:5173
```

If PowerShell refuses to run scripts: `powershell -ExecutionPolicy Bypass -File .\start.ps1`
(affects only that run). API docs: `http://127.0.0.1:8000/docs`.

Tests: `python -m pytest` in `backend`. Build a release: `.\build.ps1` in the repo root
(see README "Build a release").

### Troubleshooting (from source)

| Problem | Fix |
| --- | --- |
| "Spotify sign-in needed" / "expired" | `python cli.py login` (the server never opens a sign-in by itself) |
| Download errors in general, or "YouTube refused the download (403)" | `pip install -U yt-dlp` in the venv, restart the server |
| "YouTube bot check" | Set `COOKIES_FILE` in `backend\.env` (see Part 1 Troubleshooting for exporting cookies) |
| "yt-dlp needs Deno" / "FFmpeg not found" | Install it with winget (table above), open a new terminal, restart |
| "UI not built" when running `serve` | `npm --prefix frontend run build` |
| 400 "Invalid host header" or 403 "Cross-site request blocked" | Open the UI at `http://127.0.0.1:8000` or `http://localhost:8000`; other host names and writes from other websites are refused on purpose |
| "database is locked" | Another process has the SQLite file open (e.g. a CLI `download` while the server writes, or a DB viewer). Close it and retry; keep `DB_PATH` off OneDrive/network folders |
