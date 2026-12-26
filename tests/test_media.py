"""Audio e video con le librerie vere (ffmpeg, se installato), senza scaricare modelli."""
import shutil
import subprocess
import wave
from pathlib import Path

import pytest

from saved_radar.media import extract_audio, extract_frame, has_audio

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg non installato")


def test_whisper_can_decode_audio(tmp_path: Path) -> None:
    """Scopre versioni incompatibili tra faster-whisper e av, che altrimenti tolgono solo le trascrizioni."""
    from faster_whisper.audio import decode_audio

    path = tmp_path / "silenzio.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0" * 16000)
    assert len(decode_audio(str(path))) == 16000


@needs_ffmpeg
def test_audio_and_frame_come_from_the_video(tmp_path: Path) -> None:
    video = tmp_path / "video.mp4"
    sources = ["-f", "lavfi", "-i", "color=red:s=64x64:d=1", "-f", "lavfi", "-i", "sine=d=1"]
    subprocess.run(["ffmpeg", "-v", "error", *sources, str(video)], check=True)
    assert extract_audio(video, tmp_path / "a.wav").stat().st_size > 1000
    frame = extract_frame(video, tmp_path / "f.jpg")
    assert frame is not None and frame.stat().st_size > 0
    assert has_audio(video)


@needs_ffmpeg
def test_video_without_audio_track_is_recognized(tmp_path: Path) -> None:
    video = tmp_path / "muto.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:d=1", str(video)], check=True)
    assert not has_audio(video)
