"""Post-processing step: appends the brand outro to a rendered episode
video, and optionally adds a generated instrumental music bed. Runs
after VisualAgent's render_thread_animation() and before the manual
Adobe Express narration/caption pass -- music is now automated here;
narration and captions still are not (see ARCHITECTURE.md).
"""
import subprocess
from pathlib import Path

OUTRO_PATH = Path(__file__).resolve().parent.parent / "assets" / "kausa_outro_5s.webm"

# render_thread_animation() intentionally records for duration_seconds+1s
# as a Playwright/encoder-startup safety buffer (see lib/visual_renderer.py),
# so the last ~1-2s of every main video is a frozen final-CTA frame before
# this hard concat used to cut straight to the outro's own opening frame --
# a visible jarring jump, confirmed against real rendered output. A fade
# to black over the final FADE_DURATION_S seconds smooths that cut without
# touching the timing/buffer logic itself.
FADE_DURATION_S = 0.6


def _get_video_duration_s(path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed to read duration of {path}:\n{result.stderr}")
    return float(result.stdout.strip())


# Public alias -- callers outside this module (e.g. scripts/run_one_video.py,
# which needs the final video's real duration to generate a matching-length
# music bed) shouldn't reach into an underscore-prefixed "private" name.
get_video_duration_s = _get_video_duration_s


def append_outro(main_video_path, output_path, outro_path=None, fade=True):
    """Concatenates main_video_path + the brand outro into one silent
    video at output_path. Both inputs must already be silent (no audio
    track) -- this only ever handles video; narration/captions/music
    are still added later by hand in Adobe Express.

    fade=True (default) applies a fade-to-black over the last
    FADE_DURATION_S seconds of the main video before the concat, so the
    frozen final-CTA frame doesn't cut abruptly into the outro's opening
    frame. Pass fade=False to restore the old hard-cut behavior exactly.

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

    if fade:
        main_duration_s = _get_video_duration_s(main_video_path)
        fade_start_s = max(0.0, main_duration_s - FADE_DURATION_S)
        filter_complex = (
            f"[0:v]fade=t=out:st={fade_start_s:.3f}:d={FADE_DURATION_S}[v0];"
            f"[v0][1:v]concat=n=2:v=1:a=0[outv]"
        )
    else:
        filter_complex = "[0:v][1:v]concat=n=2:v=1:a=0[outv]"

    cmd = [
        "ffmpeg", "-y",
        "-i", str(main_video_path),
        "-i", str(outro),
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed:\n{result.stderr}")
    return str(output_path)


def add_music_track(video_path, music_wav_path, output_path, music_volume: float = 0.5):
    """Muxes a generated music WAV onto a video that currently has NO
    audio stream at all (confirmed: every video from render_thread_animation
    + append_outro is silent -- narration/captions are still added by
    hand in Adobe Express, this only ever adds the background music bed).

    Callers are expected to have already generated music_wav_path at
    (or past) the video's exact duration -- see
    lib/music_composer.generate_music_bed(), which takes duration_s
    directly. This function does NOT generate music itself, it only
    muxes an existing WAV onto an existing video; that separation
    keeps this file's job (assembly) distinct from music_composer.py's
    job (synthesis), same reasoning as append_outro not knowing how
    the outro clip itself was made.

    -shortest guards against any tiny mismatch (e.g. music generated
    a few ms longer due to sample-rate rounding) by cutting the output
    to the shorter of the two inputs -- silently trimming a few
    surplus ms of music is harmless, but audio running past the video
    end would leave a black frame with sound playing, which is not.

    music_volume scales the music's loudness (1.0 = as generated,
    0.5 = half amplitude) -- useful headroom since these beds are
    meant to sit under narration that doesn't exist yet in this
    pipeline; default errs quiet rather than loud.
    """
    if not Path(video_path).exists():
        raise FileNotFoundError(f"Video not found at {video_path}")
    if not Path(music_wav_path).exists():
        raise FileNotFoundError(f"Music WAV not found at {music_wav_path}")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(music_wav_path),
        "-filter_complex", f"[1:a]volume={music_volume}[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-shortest",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio mux failed:\n{result.stderr}")
    return str(output_path)