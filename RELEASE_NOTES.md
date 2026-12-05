# Spoteye 1.2.0

**What's new**
- **YouTube Music Premium:** real AAC 256 kbps (format 141), saved as-is (no re-encode), using your
  account's cookies. **Check Premium** in Settings tells you whether it works, and files are marked when
  YouTube sends a free stream instead.
- **YouTube and YouTube Music links** (tracks and playlists) work besides Spotify links, without a Spotify sign-in.
- **Start-up question** about Spotify Premium and YouTube Premium: your answers pick the setup screens you see.
- Without YouTube Premium, the AAC 256k preset now re-encodes from the best free stream (still marked upscaled).

**Before you use YouTube Premium:** the cookies file is like a password, so never share or upload it. Keep parallel
downloads low. YouTube may restrict accounts used for automated downloads.

Paste a Spotify or YouTube link, get tagged audio files (audio from YouTube Music). Windows 10/11, 64-bit.
Full guide: [SETUP.md](https://github.com/01gem/spoteye/blob/v1.2.0/SETUP.md).

**Install:** unzip to `%LOCALAPPDATA%\Programs\Spoteye` (not Program Files) and run `Spoteye.exe`.
SmartScreen may warn on first run: More info -> Run anyway.

**First run:** answer the two questions. For Spotify links, create an app at https://developer.spotify.com/dashboard
(Spotify Premium needed), add the Redirect URI `http://127.0.0.1:8765/callback`, paste the Client ID into Spoteye,
and sign in. Spotify only returns tracks for playlists you own or collaborate on.

**Bundled:** <filled in after build>. If downloads fail later: Settings -> Update yt-dlp.

**SHA-256** (Spoteye-1.2.0-win64.zip): `<filled in after build>`

Licensed GPL-3.0-or-later. Third-party licenses are in the zip's `licenses\` folder; source code for the bundled
Python packages is available from https://pypi.org at the versions listed in `licenses\python\THIRD_PARTY.md`.
Personal use only; downloading from YouTube may break YouTube's terms of service.
