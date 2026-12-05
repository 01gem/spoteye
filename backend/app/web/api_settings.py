"""Settings page, Spotify sign-in from the UI, and updating the bundled yt-dlp.

Writes (PUT/POST) are covered by the Origin/Host guard in main.py like every other /api route.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import col, select

from app import config
from app.config import load_settings
from app.db import get_session
from app.models import Job, MatchCache
from app.services import ytdlp_bin
from app.services.premium_check import check_premium
from app.services.env_file import update_env_file
from app.services.hints import hint
from app.web.login_task import LoginTask
from app.web.settings_form import ProfileIn, SettingsIn, SettingsOut, settings_out

router = APIRouter(prefix="/api")
BUSY_STATUSES: tuple[str, ...] = ("queued", "running")
# A YouTube Music song (Daft Punk - Get Lucky), used by Check Premium when nothing was matched yet.
PROBE_FALLBACK_VIDEO_ID: str = "4D7u5KF7SP8"
PO_TOKEN_MSG: str = (
    "Your cookies work, but YouTube didn't offer AAC 256k here, and this doesn't show whether "
    "your account is Premium: yt-dlp had to skip YouTube Music's web player, which usually carries "
    "the 256k stream, because it needs a 'PO token' yt-dlp can't create by itself. Downloads use "
    "the best free stream (Opus ~137k); AAC 256k files are re-encoded and marked upscaled."
)


class LoginStatus(BaseModel):
    running: bool
    last_error: str | None


class UpdateOut(BaseModel):
    output: str


class PremiumOut(BaseModel):
    available: bool
    message: str
    video_id: str
    audio_formats: list[str]
    po_token_skipped: bool  # 141 unknown: YouTube Music's web player needs a PO token


def login_task(request: Request) -> LoginTask:
    task: LoginTask = request.app.state.login_task
    return task


@router.get("/settings", response_model=SettingsOut)
def get_settings() -> SettingsOut:
    return settings_out(load_settings())


@router.put("/settings", response_model=SettingsOut)
def put_settings(body: SettingsIn) -> SettingsOut:
    """422 per field if invalid (see SettingsIn); applies at once (load_settings re-reads .env)."""
    update_env_file(config.ENV_PATH, body.env_values())
    return settings_out(load_settings())


@router.put("/profile", response_model=SettingsOut)
def put_profile(body: ProfileIn) -> SettingsOut:
    """Save the startup pop-up's answers (which page the UI shows)."""
    update_env_file(config.ENV_PATH, body.env_values())
    return settings_out(load_settings())


@router.post("/auth/login", status_code=202, response_model=LoginStatus)
def start_login(request: Request) -> LoginStatus:
    """Open Spotify's sign-in page in the browser; poll GET /api/auth/status for the result.

    A pending sign-in is cancelled and replaced (409 only if it doesn't stop within 3 s).
    """
    settings = load_settings()
    if not settings.spotify_client_id:
        raise HTTPException(status_code=400, detail="Set a Spotify Client ID in Settings first.")
    if not login_task(request).start(settings):
        raise HTTPException(status_code=409, detail="Previous sign-in is still closing, "
                                                    "try again in a few seconds.")  # fmt: skip
    return LoginStatus(running=True, last_error=None)


@router.post("/auth/cancel", status_code=204, response_class=Response)
def cancel_login(request: Request) -> Response:
    """Stop waiting for Spotify's approval (no-op if no sign-in is running)."""
    login_task(request).cancel()
    return Response(status_code=204)


@router.get("/auth/status", response_model=LoginStatus)
def login_status(request: Request) -> LoginStatus:
    running, last_error = login_task(request).status()
    return LoginStatus(running=running, last_error=last_error)


def _probe_video_id() -> str:
    """A YouTube Music song this user already matched: format 141 exists only for songs, so an
    ordinary video from a YouTube playlist could make Premium look broken."""
    with get_session() as session:
        matched = session.exec(
            select(MatchCache.video_id)
            .where(MatchCache.status == "matched", col(MatchCache.video_id).is_not(None))
            .order_by(col(MatchCache.matched_at).desc())
        ).first()
    return matched or PROBE_FALLBACK_VIDEO_ID


@router.post("/tools/check-premium", response_model=PremiumOut)
def check_premium_stream() -> PremiumOut:
    """Is AAC 256k (format 141) offered with the saved cookies? Asks YouTube, downloads nothing."""
    settings = load_settings()
    cookies = settings.cookies_file
    if cookies is None or not cookies.is_file():
        raise HTTPException(status_code=400, detail="Set a cookies file and save first.")
    try:
        result = check_premium(_probe_video_id(), cookies)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=f"YouTube couldn't be asked: {exc}") from exc
    if result.available:
        message = "AAC 256k (format 141) is offered with your cookies: Premium works."
    elif not result.audio_formats:
        message = hint("need_ejs")  # not a Premium problem: no audio at all
    elif result.po_token_skipped:
        message = PO_TOKEN_MSG
    else:
        message = ("AAC 256k (format 141) isn't offered with these cookies. Export them again from a "
                   "browser signed in to music.youtube.com with your Premium account. Until then "
                   "AAC 256k files are re-encoded and marked upscaled.")  # fmt: skip
    return PremiumOut(available=result.available, message=message, video_id=result.video_id,
                      audio_formats=result.audio_formats,
                      po_token_skipped=result.po_token_skipped and not result.available)  # fmt: skip


@router.post("/tools/update-ytdlp", response_model=UpdateOut)
def update_ytdlp() -> UpdateOut:
    """Run yt-dlp -U. Not while a job is queued or running (the program would be in use)."""
    if ytdlp_bin.find() is None:
        raise HTTPException(status_code=400, detail=hint("ytdlp_library"))
    with get_session() as session:
        busy = session.exec(select(Job.id).where(col(Job.status).in_(BUSY_STATUSES))).first()
    if busy is not None:
        raise HTTPException(status_code=409, detail="Wait until no job is queued or running.")
    try:
        return UpdateOut(output=ytdlp_bin.update())
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
