"""Read YouTube / YouTube Music playlists and videos with ytmusicapi (no sign-in, no API key).

Each entry becomes a TrackMeta whose spotify_id holds the 11-character video id: the video is
the audio source itself, so these tracks skip the matching step.
"""

from __future__ import annotations

import re
from typing import Any

from ytmusicapi import YTMusic

from app.services.link_parser import parse_youtube_link
from app.services.spotify_client import TrackMeta

COVER_SIZE: int = 544
_SIZED_THUMB = re.compile(r"=w\d+-h\d+")
UNREADABLE_MSG: str = (
    "Couldn't read this YouTube {what}. It may be private or deleted (unlisted links work), "
    "or YouTube couldn't be reached."
)
YOUTUBE_WATCH_URL: str = "https://www.youtube.com/watch?v={video_id}"


class YouTubeError(ValueError):
    """The playlist or video could not be read (private, deleted, or YouTube unreachable)."""


def cover_url(thumbnails: list[dict[str, Any]] | None) -> str | None:
    """Largest thumbnail; YouTube Music album art (googleusercontent) is asked for at 544 px."""
    if not thumbnails:
        return None
    best = max(thumbnails, key=lambda t: (t.get("width") or 0) * (t.get("height") or 0))
    url = best.get("url")
    if not isinstance(url, str):
        return None
    if "googleusercontent.com" in url or "ggpht.com" in url:
        return _SIZED_THUMB.sub(f"=w{COVER_SIZE}-h{COVER_SIZE}", url, count=1)
    return url


def _names(items: list[dict[str, Any]] | None) -> list[str]:
    return [n for item in items or [] if isinstance(n := item.get("name"), str) and n]


def to_track(entry: dict[str, Any], position: int) -> TrackMeta:
    """ytmusicapi playlist/watch entry -> TrackMeta (album and year only for YouTube Music songs)."""
    video_id = entry.get("videoId")
    album = entry.get("album")
    seconds = entry.get("duration_seconds")
    if not isinstance(seconds, int):
        seconds = _seconds(entry.get("duration") or entry.get("length"))
    return TrackMeta(
        spotify_id=video_id if isinstance(video_id, str) else f"unavailable-{position}",
        title=str(entry.get("title") or "Unknown title"),
        artists=_names(entry.get("artists")) or ["Unknown Artist"],
        album=str(album.get("name") or "") if isinstance(album, dict) else "",
        release_date=str(entry.get("year") or ""),
        duration_ms=seconds * 1000,
        cover_url=cover_url(entry.get("thumbnails") or entry.get("thumbnail")),
        available=isinstance(video_id, str) and entry.get("isAvailable", True) is not False,
    )


def _seconds(text: object) -> int:
    """"4:05" or "1:02:03" -> seconds (0 if unknown)."""
    if not isinstance(text, str):
        return 0
    total = 0
    for part in text.split(":"):
        if not part.isdigit():
            return 0
        total = total * 60 + int(part)
    return total


class YouTubeClient:
    """Same calls as SpotifyClient's track source (get_track, get_playlist_name/_tracks)."""

    def __init__(self, ytmusic: Any | None = None) -> None:
        self._yt = ytmusic if ytmusic is not None else YTMusic()
        self._playlists: dict[str, dict[str, Any]] = {}
        self._known: dict[str, TrackMeta] = {}

    @classmethod
    def for_job(cls, url: str, ytmusic: Any | None = None) -> YouTubeClient:
        """Client for resuming a job: its playlist is loaded once, so get_track needs no extra calls."""
        client = cls(ytmusic)
        parsed = parse_youtube_link(url)
        if parsed is not None and parsed[0] == "playlist":
            client.get_playlist_tracks(parsed[1])
        return client

    def _playlist(self, playlist_id: str) -> dict[str, Any]:
        if playlist_id not in self._playlists:
            try:
                data = self._yt.get_playlist(playlist_id, limit=None)
            except Exception as exc:
                raise YouTubeError(UNREADABLE_MSG.format(what="playlist")) from exc
            if not isinstance(data, dict):
                raise YouTubeError(UNREADABLE_MSG.format(what="playlist"))
            self._playlists[playlist_id] = data
        return self._playlists[playlist_id]

    def get_playlist_name(self, playlist_id: str) -> str:
        return str(self._playlist(playlist_id).get("title") or playlist_id)

    def get_playlist_tracks(self, playlist_id: str) -> list[TrackMeta]:
        entries = self._playlist(playlist_id).get("tracks") or []
        tracks = [to_track(entry, i) for i, entry in enumerate(entries, start=1)]
        self._known.update((t.spotify_id, t) for t in tracks)
        return tracks

    def get_track(self, video_id: str) -> TrackMeta:
        """One video; YouTube Music's watch data gives artists and album for songs."""
        if video_id in self._known:
            return self._known[video_id]
        try:
            entries = self._yt.get_watch_playlist(videoId=video_id, limit=1).get("tracks") or []
        except Exception as exc:
            raise YouTubeError(UNREADABLE_MSG.format(what="video")) from exc
        entry = next((e for e in entries if e.get("videoId") == video_id), None)
        if entry is None:
            raise YouTubeError(UNREADABLE_MSG.format(what="video"))
        track = to_track(entry, 1)
        self._known[video_id] = track
        return track
