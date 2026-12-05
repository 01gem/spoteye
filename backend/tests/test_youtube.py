"""YouTube playlist/video links and the YouTube Premium (AAC 256k) option. No network."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_api import client, env  # noqa: F401  (pytest fixtures)
from test_api_settings import form

from app.config import load_settings
from app.db import get_session
from app.models import MatchCache
from app.services import job_setup
from app.services.link_parser import link_source, parse_link, parse_youtube_link
from app.services.premium_check import PremiumCheck
from app.services.presets import Preset, format_selector, plan_output, premium_missed
from app.services.reports import missing_lines
from app.services.spotify_client import TrackMeta
from app.services.youtube_client import YouTubeClient, YouTubeError, cover_url, to_track
from app.web import api_settings, auth, job_queue

PL = "PLOzDu-MXXLljymo0oXEkTSLKf5TqxY-JN"
YT_PLAYLIST_URL = f"https://www.youtube.com/playlist?list={PL}"


# --- links -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("url", "expected"), [
    (YT_PLAYLIST_URL, ("playlist", PL)),
    (f"https://music.youtube.com/playlist?list={PL}&si=abc", ("playlist", PL)),
    (f"https://www.youtube.com/watch?v=jrTMMG0zJyI&list={PL}&index=3", ("playlist", PL)),
    (f"https://music.youtube.com/browse/VL{PL}", ("playlist", PL)),
    ("https://music.youtube.com/playlist?list=RDCLAK5uy_kmPRjHDECIcuVwnKsx2Ng7fyNgFKWNJFs",
     ("playlist", "RDCLAK5uy_kmPRjHDECIcuVwnKsx2Ng7fyNgFKWNJFs")),
    ("https://youtu.be/jrTMMG0zJyI?t=10", ("track", "jrTMMG0zJyI")),
    ("https://m.youtube.com/watch?v=jrTMMG0zJyI", ("track", "jrTMMG0zJyI")),
    ("https://www.youtube.com/shorts/jrTMMG0zJyI", ("track", "jrTMMG0zJyI")),
])  # fmt: skip
def test_parse_youtube_links(url: str, expected: tuple[str, str]) -> None:
    assert parse_youtube_link(url) == expected
    link = parse_link(url)
    assert (link.source, link.kind, link.id) == ("youtube", *expected)


@pytest.mark.parametrize(("url", "words"), [
    ("https://www.youtube.com/watch?v=jrTMMG0zJyI&list=RDjrTMMG0zJyI", "never end"),
    ("https://music.youtube.com/watch?v=jrTMMG0zJyI&list=RDAMVMjrTMMG0zJyI", "never end"),
    ("https://www.youtube.com/playlist?list=LL", "private"),
    ("https://www.youtube.com/playlist?list=WL", "private"),
    ("https://www.youtube.com/playlist", "no list="),
    ("https://www.youtube.com/watch?v=short", "video id"),
    ("https://www.youtube.com/@somechannel", "playlist link"),
])  # fmt: skip
def test_unusable_youtube_links_explain_why(url: str, words: str) -> None:
    with pytest.raises(ValueError, match=words):
        parse_link(url)


def test_other_links() -> None:
    assert parse_youtube_link("https://open.spotify.com/track/3D110t9ctcoOoylXsc3iR8") is None
    assert parse_link("spotify:track:3D110t9ctcoOoylXsc3iR8").source == "spotify"
    with pytest.raises(ValueError, match="Spotify or YouTube"):
        parse_link("https://example.com/x")
    assert link_source(YT_PLAYLIST_URL) == "youtube"
    assert link_source("https://open.spotify.com/playlist/0FeBuGJJDqiFwbzeB2YDeZ") == "spotify"
    assert link_source("url") == "spotify"


# --- YouTube client ----------------------------------------------------------------------------

SONG = {"videoId": "4D7u5KF7SP8", "title": "Get Lucky", "duration_seconds": 370,
        "artists": [{"name": "Daft Punk", "id": "x"}, {"name": "Pharrell Williams", "id": "y"}],
        "album": {"name": "Random Access Memories", "id": "z"}, "year": "2013",
        "thumbnails": [{"url": "https://lh3.googleusercontent.com/abc=w60-h60-l90-rj", "width": 60, "height": 60},
                       {"url": "https://lh3.googleusercontent.com/abc=w120-h120-l90-rj", "width": 120, "height": 120}]}  # fmt: skip
VIDEO = {"videoId": "jrTMMG0zJyI", "title": "Lofi Mix", "duration": "40:02", "album": None,
         "artists": [{"name": "the bootleg boy"}],
         "thumbnails": [{"url": "https://i.ytimg.com/vi/jrTMMG0zJyI/hqdefault.jpg", "width": 400, "height": 225}]}  # fmt: skip
GONE = {"videoId": None, "title": "[Deleted video]", "artists": None, "isAvailable": False}


class FakeYTMusic:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[str] = []

    def get_playlist(self, playlist_id: str, limit: int | None = 100) -> dict[str, Any]:
        self.calls.append(f"playlist:{playlist_id}:{limit}")
        if self.fail:
            raise KeyError("contents")
        return {"id": playlist_id, "title": "Weekend", "tracks": [SONG, VIDEO, GONE]}

    def get_watch_playlist(self, videoId: str, limit: int = 25) -> dict[str, Any]:  # noqa: N803
        self.calls.append(f"watch:{videoId}")
        return {"tracks": [entry for entry in (SONG, VIDEO) if entry["videoId"] == videoId]}


def test_to_track_song_and_video() -> None:
    song = to_track(SONG, 1)
    assert (song.spotify_id, song.artists, song.album, song.release_date, song.duration_ms) == (
        "4D7u5KF7SP8", ["Daft Punk", "Pharrell Williams"], "Random Access Memories", "2013", 370_000)
    assert song.cover_url == "https://lh3.googleusercontent.com/abc=w544-h544-l90-rj"
    video = to_track(VIDEO, 2)
    assert (video.album, video.duration_ms, video.available) == ("", 2402_000, True)
    assert video.cover_url == "https://i.ytimg.com/vi/jrTMMG0zJyI/hqdefault.jpg"
    gone = to_track(GONE, 3)
    assert (gone.spotify_id, gone.available, gone.artists) == ("unavailable-3", False, ["Unknown Artist"])
    assert cover_url(None) is None


def test_client_reads_playlist_once_and_serves_its_tracks() -> None:
    fake = FakeYTMusic()
    client = YouTubeClient.for_job(YT_PLAYLIST_URL, fake)
    assert client.get_playlist_name(PL) == "Weekend"
    assert [t.spotify_id for t in client.get_playlist_tracks(PL)] == [
        "4D7u5KF7SP8", "jrTMMG0zJyI", "unavailable-3"]  # fmt: skip
    assert client.get_track("jrTMMG0zJyI").title == "Lofi Mix"
    assert fake.calls == [f"playlist:{PL}:None"]  # all tracks, one request


def test_client_single_video_and_errors() -> None:
    assert YouTubeClient(FakeYTMusic()).get_track("4D7u5KF7SP8").album == "Random Access Memories"
    with pytest.raises(YouTubeError, match="private or deleted"):
        YouTubeClient(FakeYTMusic()).get_track("zzzzzzzzzzz")
    with pytest.raises(YouTubeError, match="playlist"):
        YouTubeClient(FakeYTMusic(fail=True)).get_playlist_tracks(PL)


def test_load_tracks_youtube_needs_no_spotify_client() -> None:
    loaded = job_setup.load_tracks(YT_PLAYLIST_URL, 2, youtube=YouTubeClient(FakeYTMusic()))
    assert (loaded.source, loaded.kind, loaded.spotify_id, loaded.playlist_name) == (
        "youtube", "playlist", PL, "Weekend")
    assert len(loaded.tracks) == 2


def test_missing_report_links_to_youtube() -> None:
    from app.models import TrackRecord

    records = [TrackRecord(job_id=1, spotify_id="jrTMMG0zJyI", position=1, title="A", artists="B",
                           status="failed"),
               TrackRecord(job_id=1, spotify_id="unavailable-2", position=2, title="[Deleted video]",
                           artists="Unknown Artist", status="not_found")]  # fmt: skip
    lines = missing_lines(records, "youtube")
    assert "https://www.youtube.com/watch?v=jrTMMG0zJyI" in lines[0]
    assert lines[1].endswith("| - | not_found")


# --- Premium ----------------------------------------------------------------------------------


def test_format_selector_asks_for_141_only_with_premium() -> None:
    assert format_selector(Preset.AAC256, premium=True) == "141/bestaudio"
    assert format_selector(Preset.BEST, premium=True) == "141/bestaudio"
    assert format_selector(Preset.MP3_320, premium=True) == "bestaudio"
    assert format_selector(Preset.AAC256, premium=False) == "bestaudio"
    assert format_selector(Preset.BEST, premium=False) == "bestaudio"


def test_premium_stream_is_copied_and_a_miss_is_upscaled() -> None:
    assert not plan_output(Preset.AAC256, "mp4a.40.2", 256.0).upscaled
    assert not premium_missed(Preset.AAC256, True, "mp4a.40.2", 256.0)
    assert plan_output(Preset.AAC256, "opus", 135.0).upscaled
    assert premium_missed(Preset.AAC256, True, "opus", 135.0)
    assert premium_missed(Preset.BEST, True, "opus", 135.0)
    assert not premium_missed(Preset.AAC256, False, "opus", 135.0)  # no Premium, no note
    assert not premium_missed(Preset.MP3_V0, True, "opus", 135.0)


def test_premium_flag_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YOUTUBE_PREMIUM", "true")
    assert load_settings().youtube_premium is True
    monkeypatch.setenv("YOUTUBE_PREMIUM", "no")
    assert load_settings().youtube_premium is False


def test_premium_needs_a_cookies_file(client: TestClient, env: Path, env_file: Path) -> None:
    res = client.put("/api/settings", json=form(env, youtube_premium=True))
    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "youtube_premium"]
    cookies = env / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    res = client.put("/api/settings", json=form(env, cookies_file=str(cookies), youtube_premium=True))
    assert res.status_code == 200, res.text
    assert res.json()["youtube_premium"] is True
    assert "YOUTUBE_PREMIUM=true" in env_file.read_text(encoding="utf-8")


def test_check_premium(client: TestClient, env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.post("/api/tools/check-premium").status_code == 400  # no cookies file
    cookies = env / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("COOKIES_FILE", str(cookies))
    seen: list[str] = []

    def fake_check(video_id: str, cookies_file: Path) -> PremiumCheck:
        seen.append(video_id)
        return PremiumCheck(video_id == "vid12345678", video_id, ["140 m4a 129k", "251 webm 135k"])

    monkeypatch.setattr(api_settings, "check_premium", fake_check)
    body = client.post("/api/tools/check-premium").json()  # nothing matched yet: built-in song
    assert seen == [api_settings.PROBE_FALLBACK_VIDEO_ID]
    assert body["available"] is False and "upscaled" in body["message"]
    with get_session() as session:
        session.add(MatchCache(spotify_id="sp1", video_id="vid12345678", score=0.9, status="matched"))
        session.commit()
    body = client.post("/api/tools/check-premium").json()  # a song the user matched wins
    assert seen[-1] == "vid12345678"
    assert body["available"] is True and "Premium works" in body["message"]


# --- startup profile (Spotify Premium / YouTube Premium answers) ------------------------------


def test_profile_starts_unanswered_and_saves(client: TestClient, env_file: Path) -> None:
    settings = client.get("/api/settings").json()
    assert (settings["spotify_premium"], settings["youtube_premium_account"]) == (None, None)
    res = client.put("/api/profile", json={"spotify_premium": False, "youtube_premium_account": True})
    assert res.status_code == 200, res.text
    assert (res.json()["spotify_premium"], res.json()["youtube_premium_account"]) == (False, True)
    text = env_file.read_text(encoding="utf-8")
    assert "SPOTIFY_PREMIUM=no" in text and "YOUTUBE_PREMIUM_ACCOUNT=yes" in text
    assert client.get("/api/settings").json()["spotify_premium"] is False
    assert client.put("/api/profile", json={"spotify_premium": True}).status_code == 422


def test_no_youtube_premium_turns_premium_streams_off(client: TestClient, env: Path,
                                                      env_file: Path) -> None:  # fmt: skip
    cookies = env / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    client.put("/api/settings", json=form(env, cookies_file=str(cookies), youtube_premium=True))
    res = client.put("/api/profile", json={"spotify_premium": True, "youtube_premium_account": False})
    assert res.json()["youtube_premium"] is False
    assert res.json()["cookies_file"] == str(cookies)  # the cookies file stays (bot checks)


@pytest.mark.parametrize("value", ["", "maybe"])
def test_unclear_answer_asks_again(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPOTIFY_PREMIUM", value)
    assert load_settings().spotify_premium is None


def test_spotify_links_refused_without_spotify_premium(client: TestClient,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    client.put("/api/profile", json={"spotify_premium": False, "youtube_premium_account": False})
    spotify_url = "https://open.spotify.com/playlist/0FeBuGJJDqiFwbzeB2YDeZ"
    for path in ("/api/resolve", "/api/jobs"):
        res = client.post(path, json={"url": spotify_url})
        assert res.status_code == 403
        assert "Spotify Premium" in res.json()["detail"]
    monkeypatch.setattr(job_setup, "YouTubeClient", lambda: YouTubeClient(FakeYTMusic()))
    assert client.post("/api/resolve", json={"url": YT_PLAYLIST_URL}).status_code == 200


# --- YouTube jobs through the API --------------------------------------------------------------


class NoMatcher:
    def match(self, track: TrackMeta) -> Any:
        pytest.fail("YouTube tracks must not be matched")


def test_youtube_job_runs_without_spotify_or_matching(client: TestClient, env: Path,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.setattr(auth, "token_status", lambda _settings: "missing")
    monkeypatch.setattr(job_setup, "YouTubeClient", lambda: YouTubeClient(FakeYTMusic()))
    monkeypatch.setattr(job_queue, "Matcher", NoMatcher)

    preview = client.post("/api/resolve", json={"url": YT_PLAYLIST_URL})
    assert preview.status_code == 200, preview.text
    assert (preview.json()["source"], preview.json()["name"]) == ("youtube", "Weekend")

    res = client.post("/api/jobs", json={"url": YT_PLAYLIST_URL, "preset": "aac256"})
    assert res.status_code == 201, res.text
    job_id = res.json()["job_id"]
    deadline = time.monotonic() + 10
    while (detail := client.get(f"/api/jobs/{job_id}").json())["status"] not in ("partial", "done"):
        assert time.monotonic() < deadline, detail["status"]
        time.sleep(0.05)
    assert detail["source"] == "youtube"
    statuses = {r["spotify_id"]: (r["status"], r["video_id"]) for r in detail["records"]}
    assert statuses == {"4D7u5KF7SP8": ("done", "4D7u5KF7SP8"), "jrTMMG0zJyI": ("done", "jrTMMG0zJyI"),
                        "unavailable-3": ("not_found", None)}  # fmt: skip
    missing = (Path(detail["out_dir"]) / "_missing.txt").read_text(encoding="utf-8")
    assert "[Deleted video]" in missing

    record_id = next(r["id"] for r in detail["records"] if r["status"] == "not_found")
    choose = client.post(f"/api/jobs/{job_id}/tracks/{record_id}/choose", json={"video_id": "jrTMMG0zJyI"})
    assert choose.status_code == 409
    assert client.get(f"/api/jobs/{job_id}/tracks/{record_id}/candidates").status_code == 409


def test_download_asks_for_141_and_labels_a_miss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import Settings
    from app.services import pipeline
    from app.services.downloader import DownloadedAudio
    from app.services.pipeline import WorkItem, download_track

    asked: list[str] = []

    def fake_download(video_id: str, temp_dir: Path, selector: str, cookies: str | None) -> DownloadedAudio:
        asked.append(selector)
        path = temp_dir / f"{video_id}.webm"
        path.write_bytes(b"audio")
        return DownloadedAudio(path, video_id, "251", "opus", 135.0, "webm")

    monkeypatch.setattr(pipeline, "download_audio", fake_download)
    monkeypatch.setattr(pipeline, "transcode", lambda src, dst, args: dst.write_bytes(b"out"))
    monkeypatch.setattr(pipeline, "tag_file", lambda *args: None)
    monkeypatch.setattr(pipeline, "fetch_cover", lambda url: None)
    track = to_track(SONG, 1)
    settings = Settings("", "", tmp_path, tmp_path / "cookies.txt", youtube_premium=True)

    result = download_track(WorkItem(1, track, track.spotify_id, None), Preset.AAC256, tmp_path, settings)
    assert asked == ["141/bestaudio"]
    assert (result.status, result.source, result.upscaled) == (
        "done", "opus 135k (Premium stream not received)", True)

    free = Settings("", "", tmp_path, None)
    result = download_track(WorkItem(2, track, track.spotify_id, None), Preset.AAC256, tmp_path / "b", free)
    assert asked[-1] == "bestaudio"
    assert (result.source, result.upscaled) == ("opus 135k", True)


def test_no_audio_at_all_points_to_the_challenge_solver(client: TestClient, env: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    from app.services.errors import NEED_EJS, friendly_error

    cookies = env / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("COOKIES_FILE", str(cookies))
    monkeypatch.setattr(api_settings, "check_premium",
                        lambda video_id, _c: PremiumCheck(False, video_id, []))  # only images  # fmt: skip
    body = client.post("/api/tools/check-premium").json()
    assert body["available"] is False and "yt-dlp-ejs" in body["message"]
    raw = ("ERROR: [youtube] JkBwtOEvoXU: Requested format is not available. "
           "Use --list-formats for a list of available formats")  # fmt: skip
    assert friendly_error(raw) == NEED_EJS
    assert "challenge_solver" in client.get("/api/health").json()


def test_po_token_skip_is_not_blamed_on_the_cookies(client: TestClient, env: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    from app.services.premium_check import po_token_skipped

    warning = ("[youtube] JkBwtOEvoXU: web_music client https formats require a GVS PO Token which "
               "was not provided. They will be skipped as they may yield HTTP Error 403.")  # fmt: skip
    assert po_token_skipped(warning) and not po_token_skipped("Some formats may be missing")
    cookies = env / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("COOKIES_FILE", str(cookies))
    monkeypatch.setattr(api_settings, "check_premium", lambda video_id, _c: PremiumCheck(
        False, video_id, ["140 m4a 130k", "251 webm 137k"], po_token_skipped=True))  # fmt: skip
    body = client.post("/api/tools/check-premium").json()
    assert body["po_token_skipped"] is True
    assert "PO token" in body["message"] and "Export them again" not in body["message"]
