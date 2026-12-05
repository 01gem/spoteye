"""Parse Spotify and YouTube / YouTube Music links into (source, kind, id)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qs, urlsplit

KINDS: tuple[str, ...] = ("track", "playlist", "album")
Source = Literal["spotify", "youtube"]

_ID = r"(?P<id>[A-Za-z0-9]{22})"
_KIND = r"(?P<kind>track|playlist|album)"

_URL_RE = re.compile(
    r"^https?://open\.spotify\.com/"
    r"(?:intl-[A-Za-z]{2,3}(?:[-_][A-Za-z]{2,4})?/)?"
    rf"{_KIND}/{_ID}"
    r"/?(?:[?#].*)?$"
)
_URI_RE = re.compile(rf"^spotify:{_KIND}:{_ID}$")

YOUTUBE_HOSTS: frozenset[str] = frozenset(
    {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
)
SHORT_HOST: str = "youtu.be"
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
PLAYLIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,64}$")
MIX_MSG: str = (
    "YouTube Mix and radio playlists never end, so they can't be downloaded. "
    "Save the songs to a playlist of your own and paste that link."
)
PERSONAL_MSG: str = (
    "Liked videos and Watch later are private to your account. Copy the songs to a public or "
    "unlisted playlist and paste that link."
)


@dataclass(frozen=True)
class ParsedLink:
    source: Source
    kind: str  # "track" | "playlist" | "album" (Spotify only)
    id: str


def parse_spotify_link(url: str) -> tuple[str, str]:
    """Return (kind, id) for a Spotify track/playlist/album URL or URI.

    Raises ValueError if the input is not a recognised Spotify link.
    """
    candidate = url.strip()
    match = _URL_RE.match(candidate) or _URI_RE.match(candidate)
    if match is None:
        raise ValueError(f"Not a supported Spotify link: {url!r}")
    return match.group("kind"), match.group("id")


def _check_playlist_id(playlist_id: str) -> str:
    if playlist_id in ("LL", "WL", "LM"):
        raise ValueError(PERSONAL_MSG)
    # RD... are generated mixes (endless); RDCLAK5uy_... are curated YouTube Music playlists.
    if playlist_id.startswith("RD") and not playlist_id.startswith("RDCLAK"):
        raise ValueError(MIX_MSG)
    if not PLAYLIST_ID_RE.match(playlist_id):
        raise ValueError(f"Not a valid YouTube playlist id: {playlist_id!r}")
    return playlist_id


def parse_youtube_link(url: str) -> tuple[str, str] | None:
    """(kind, id) for a YouTube / YouTube Music playlist or video link; None if it isn't one.

    A watch link that carries list= is taken as the playlist. Raises ValueError for YouTube
    links that can't be downloaded (mixes, Liked videos, Watch later, malformed ids).
    """
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower()
    query = parse_qs(parts.query)
    playlist = (query.get("list") or [""])[0]
    path = parts.path.rstrip("/")
    if host == SHORT_HOST:
        video = path.lstrip("/")
    elif host in YOUTUBE_HOSTS:
        if path.startswith("/browse/VL"):  # music.youtube.com/browse/VLPL...
            return "playlist", _check_playlist_id(path.removeprefix("/browse/VL"))
        if path == "/playlist":
            if not playlist:
                raise ValueError("This YouTube playlist link has no list= id.")
            return "playlist", _check_playlist_id(playlist)
        if path == "/watch":
            video = (query.get("v") or [""])[0]
        elif path.startswith("/shorts/"):
            video = path.removeprefix("/shorts/")
        else:
            raise ValueError("Paste a YouTube playlist link (youtube.com/playlist?list=…) "
                             "or a video link.")  # fmt: skip
    else:
        return None
    if playlist:
        return "playlist", _check_playlist_id(playlist)
    if not VIDEO_ID_RE.match(video):
        raise ValueError("This YouTube link has no valid video id.")
    return "track", video


def parse_link(url: str) -> ParsedLink:
    """Spotify or YouTube link -> ParsedLink. Raises ValueError for anything else."""
    youtube = parse_youtube_link(url)
    if youtube is not None:
        return ParsedLink("youtube", *youtube)
    try:
        kind, item_id = parse_spotify_link(url)
    except ValueError:
        raise ValueError(f"Not a supported Spotify or YouTube link: {url!r}") from None
    return ParsedLink("spotify", kind, item_id)


def link_source(url: str) -> Source:
    """Which service a stored job URL belongs to (anything unparseable counts as Spotify)."""
    try:
        return "youtube" if parse_youtube_link(url) is not None else "spotify"
    except ValueError:
        return "spotify"
