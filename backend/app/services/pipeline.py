"""Two phases: sequential cached matching (main thread), then concurrent download/transcode/tag.

Workers never touch the database: they receive plain values and return a TrackResult.
"""

from __future__ import annotations

import logging
import os
import random
import shutil
import tempfile
import time
from collections.abc import Callable, Generator
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.config import Settings
from app.services import progress
from app.services.downloader import download_audio, fetch_cover
from app.services.errors import friendly_error
from app.services.filenames import build_filename, existing_output
from app.services.match_cache import match_all
from app.services.presets import NO_PREMIUM_NOTE, Preset, describe_output, describe_source
from app.services.presets import format_selector, plan_output, premium_missed
from app.services.progress import ProgressFn
from app.services.spotify_client import TrackMeta
from app.services.tagger import tag_file
from app.services.transcoder import transcode

__all__ = ["TrackResult", "WorkItem", "Worker", "existing_output", "fetch_cover", "match_all",
           "download_track", "download_all", "cleanup_tmp"]  # fmt: skip

Status = Literal["done", "skipped", "not_found", "review_skipped", "failed"]
TMP_DIR_NAME: str = ".spoteye_tmp"
log = logging.getLogger(__name__)


@dataclass
class TrackResult:
    track: TrackMeta
    status: Status
    path: Path | None = None
    source: str = ""
    output: str = ""
    upscaled: bool = False
    error: str | None = None


@dataclass(frozen=True)
class WorkItem:
    key: int  # caller's id for this track (TrackRecord.id)
    track: TrackMeta
    video_id: str
    index: int | None  # number in the file name (playlists only)


Worker = Callable[[WorkItem, Preset, Path, Settings], TrackResult]


def download_track(item: WorkItem, preset: Preset, out_dir: Path, settings: Settings) -> TrackResult:
    """Download -> transcode -> cover -> tag one matched track (same steps as M3)."""
    track = item.track
    tmp_dir: Path | None = None
    try:
        tmp_root = out_dir / TMP_DIR_NAME
        tmp_root.mkdir(parents=True, exist_ok=True)
        tmp_dir = Path(tempfile.mkdtemp(dir=tmp_root))
        cookies = str(settings.cookies_file) if settings.cookies_file else None
        premium = settings.youtube_premium
        audio = download_audio(item.video_id, tmp_dir, format_selector(preset, premium), cookies)
        plan = plan_output(preset, audio.acodec, audio.abr)
        source = describe_source(audio.acodec, audio.abr)
        if premium_missed(preset, premium, audio.acodec, audio.abr):
            source = f"{source} ({NO_PREMIUM_NOTE})"
        name = build_filename(track, plan.ext, item.index, out_dir)
        # Convert + tag here (short name: the temp path is longer than the final one), so the
        # final name appears only complete.
        staged = tmp_dir / "out" / f"track.{plan.ext}"
        staged.parent.mkdir()
        progress.report("converting")
        transcode(audio.path, staged, plan.ffmpeg_args)
        progress.report("tagging")
        tag_file(staged, track, fetch_cover(track.cover_url))
        final = out_dir / name
        os.replace(staged, final)  # same drive (tmp is inside out_dir) -> atomic
        return TrackResult(
            track, "done", path=final, source=source, output=describe_output(plan),
            upscaled=plan.upscaled,
        )  # fmt: skip
    except Exception as exc:
        log.exception("Download failed: %s - %s", track.spotify_id, track.title)
        return TrackResult(track, "failed", error=friendly_error(str(exc) or type(exc).__name__))
    finally:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def download_all(
    items: list[WorkItem],
    preset: Preset,
    out_dir: Path,
    settings: Settings,
    max_workers: int,
    worker: Worker = download_track,
    sleep: Callable[[float], None] = time.sleep,
    on_progress: ProgressFn | None = None,
) -> Generator[tuple[WorkItem, TrackResult]]:
    """Phase 2: run worker concurrently and yield (item, result) as each finishes."""

    def run(item: WorkItem) -> TrackResult:
        token = progress.bind(item.key, on_progress) if on_progress is not None else None
        try:
            sleep(random.uniform(1, 3))
            return worker(item, preset, out_dir, settings)  # reports for item.key in this thread
        finally:
            if token is not None:
                progress.reset(token)

    pool = ThreadPoolExecutor(max_workers=max(1, max_workers))
    try:
        futures: dict[Future[TrackResult], WorkItem] = {pool.submit(run, i): i for i in items}
        for future in as_completed(futures):
            item = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                result = TrackResult(item.track, "failed", error=str(exc) or type(exc).__name__)
            yield item, result
    finally:
        pool.shutdown(wait=True, cancel_futures=True)  # Ctrl+C: drop queued tracks


def cleanup_tmp(out_dir: Path) -> None:
    """Remove the temp folder once all workers are finished (only if empty)."""
    try:
        (out_dir / TMP_DIR_NAME).rmdir()
    except OSError:
        pass
