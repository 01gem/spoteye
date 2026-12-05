"""Ask YouTube which audio formats it offers with the user's cookies (nothing is downloaded).

Format 141 (AAC 256k) in the list means the cookies belong to a YouTube (Music) Premium account.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yt_dlp

from app.services import ytdlp_bin
from app.services.downloader import YTM_WATCH_URL, _SilentLogger
from app.services.presets import PREMIUM_FORMAT

PROBE_TIMEOUT_S: float = 60


@dataclass(frozen=True)
class PremiumCheck:
    available: bool
    video_id: str
    audio_formats: list[str]  # e.g. ["140 m4a 129k", "251 webm 135k"]
    # yt-dlp skipped YouTube Music's web player for lack of a PO token: that client usually
    # carries format 141, so a missing 141 then says nothing about the cookies.
    po_token_skipped: bool = False


class _WarningLog(_SilentLogger):
    """Prints nothing; keeps yt-dlp's warnings so the check can explain a missing 141."""

    def __init__(self) -> None:
        self.warnings: list[str] = []

    def warning(self, msg: str) -> None:
        self.warnings.append(msg)


def po_token_skipped(text: str) -> bool:
    return "web_music" in text and "PO Token" in text


def _format_label(fmt: dict[str, Any]) -> str:
    abr = fmt.get("abr")
    rate = f" {round(abr)}k" if isinstance(abr, (int, float)) and abr else ""
    return f"{fmt.get('format_id')} {fmt.get('ext') or '?'}{rate}"


def _formats(url: str, cookies_file: str) -> tuple[list[dict[str, Any]], str]:
    """The video's formats and yt-dlp's warnings (as one text)."""
    exe = ytdlp_bin.find()
    if exe is None:
        # format "all": list every format without picking one, so a video that offers no audio
        # (unsolved JS challenge: only storyboard images) is reported instead of raising.
        log = _WarningLog()
        opts = {"cookiefile": cookies_file, "quiet": True, "noplaylist": True,
                "skip_download": True, "format": "all", "logger": log}  # fmt: skip
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False) or {}
        warnings = "\n".join(log.warnings)
    else:
        try:
            result = ytdlp_bin.run([str(exe), "-J", "-f", "all", "--no-playlist", "--cookies",
                                    cookies_file, url], PROBE_TIMEOUT_S)  # fmt: skip
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"yt-dlp did not answer within {PROBE_TIMEOUT_S:.0f} s") from exc
        if result.returncode != 0:
            lines = [line for line in result.stderr.splitlines() if line.strip()]
            raise RuntimeError(lines[-1] if lines else f"yt-dlp exit code {result.returncode}")
        info = json.loads(result.stdout or "{}")
        warnings = result.stderr
    formats = info.get("formats") if isinstance(info, dict) else None
    return [f for f in formats or [] if isinstance(f, dict)], warnings


def check_premium(video_id: str, cookies_file: Path) -> PremiumCheck:
    """RuntimeError if YouTube could not be asked (network, bot check, bad cookies file)."""
    try:
        formats, warnings = _formats(YTM_WATCH_URL.format(video_id=video_id), str(cookies_file))
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(str(exc) or type(exc).__name__) from exc
    audio = [f for f in formats if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")]
    ids = {str(f.get("format_id") or "").split("-")[0] for f in audio}
    return PremiumCheck(PREMIUM_FORMAT in ids, video_id, [_format_label(f) for f in audio],
                        po_token_skipped(warnings))
