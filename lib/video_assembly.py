"""Post-processing step: appends the brand outro to a rendered episode
video. Runs after VisualAgent's render_thread_animation() and before
the manual Adobe Express narration/caption/music pass. Kept as a
separate, explicit function rather than folded into VisualAgent itself
-- the outro is a brand-new convention, not yet run against a real
batch of episodes, so it shouldn't silently become mandatory yet.
"""
import subprocess
from pathlib import Path

OUTRO_PATH = Path(__file__).resolve().parent.parent / "assets" / "kausa_outro_5s.webm"


def append_outro(main_video_path, output_path, outro_path=None):
    """Concatenates main_video_path + the brand outro into one silent
    video at output_path. Both inputs must already be silent (no audio
    track) -- this only ever handles video; narration/captions/music
    are still added later by hand in Adobe Express.

    Uses ffmpeg's filter_complex concat rather than the concat demuxer,
    so it makes no assumption that the main video and the outro share
    an identical codec/container (main is typically .webm from
    Playwright; the outro ships as .webm too, but this works even if
    that changes later).
    """
    outro = Path(outro_path) if outro_path else OUTRO_PATH
    if not outro.exists():
        raise FileNotFoundError(f"Outro not found at {outro}")
    if not Path(main_video_path).exists():
        raise FileNotFoundError(f"Main video not found at {main_video_path}")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(main_video_path),
        "-i", str(outro),
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[outv]",
        "-map", "[outv]",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed:\n{result.stderr}")
    return str(output_path)