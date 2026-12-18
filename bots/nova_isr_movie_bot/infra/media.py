"""FFmpeg/FFprobe helpers: hashing, probing, trailers and thumbnails.

Everything here is blocking and touches no database, so it can run in a thread.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


TRAILER_LIMIT_BYTES = 49 * 1024 * 1024
THUMB_MAX_SIDE = 320
THUMB_LIMIT_BYTES = 200 * 1024


@dataclass(frozen=True)
class MediaInfo:
    duration: float
    width: int
    height: int
    has_audio: bool


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe(path: Path) -> MediaInfo:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=60,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video:
        raise ValueError(f"{path.name} has no video stream")
    return MediaInfo(
        duration=float(data["format"]["duration"]),
        width=int(video["width"]),
        height=int(video["height"]),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
    )


def trailer_window(duration: float, preview_seconds: int, start: float | None) -> tuple[float, float]:
    """Pick (start, length): never more than a third of the film, never past 80%.

    The default start is 10% in, so the trailer opens the story instead of
    giving away the ending.
    """
    length = min(float(preview_seconds), duration / 3)
    latest = max(0.0, duration * 0.8 - length)
    wanted = duration * 0.1 if start is None else start
    return round(min(max(0.0, wanted), latest), 3), round(length, 3)


def build_trailer(source: Path, target: Path, info: MediaInfo, start: float, length: float,
                  max_height: int) -> None:
    fade_out = max(0.0, length - 1)
    video_filter = (
        f"scale=-2:'min({max_height},ih)',"
        f"fade=t=in:st=0:d=1,fade=t=out:st={fade_out}:d=1"
    )
    command = [
        "ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(source), "-t", str(length),
        "-map", "0:v:0", "-vf", video_filter,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-maxrate", "4M", "-bufsize", "8M", "-pix_fmt", "yuv420p",
    ]
    if info.has_audio:
        command += ["-map", "0:a:0", "-af", f"afade=t=in:st=0:d=1,afade=t=out:st={fade_out}:d=1",
                    "-c:a", "aac", "-b:a", "128k"]
    command += ["-map_metadata", "-1", "-sn", "-movflags", "+faststart", str(target)]
    subprocess.run(command, check=True, timeout=600)
    if target.stat().st_size > TRAILER_LIMIT_BYTES:
        target.unlink()
        raise ValueError(f"trailer for {source.name} is larger than 49 MiB")


def build_thumbnail(source: Path, target: Path, at: float | None = None) -> None:
    """Write a JPEG at most 320 px on its longest side and under 200 kB.

    `source` is a poster image, or a video when `at` gives the frame time.
    """
    for quality in (4, 8, 14, 24):
        command = ["ffmpeg", "-v", "error", "-y"]
        if at is not None:
            command += ["-ss", str(at)]
        command += [
            "-i", str(source), "-frames:v", "1",
            "-vf", f"scale={THUMB_MAX_SIDE}:{THUMB_MAX_SIDE}:force_original_aspect_ratio=decrease",
            "-q:v", str(quality), str(target),
        ]
        subprocess.run(command, check=True, timeout=60)
        if target.stat().st_size <= THUMB_LIMIT_BYTES:
            return
    target.unlink()
    raise ValueError(f"could not make a thumbnail under 200 kB from {source.name}")
