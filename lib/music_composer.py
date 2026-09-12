"""Generates short instrumental background music beds as WAV files,
using only the pure-numpy synthesis primitives in lib/audio_synth.py --
no audio device dependency anywhere (see that file's docstring for why
this matters for eventual CI use).

Five styles, one per visual template category already built in
assets/thread_animation_*.html, so a production can pick a matching
music style the same way it picks --template-style:

    field_guide / watercolor -> "warm_acoustic"
    chalkboard               -> "playful_light"
    blueprint                -> "minimal_pulse"
    neonnoir                 -> "synth_drive"
    observatory               -> "ambient_swell"

Each style function takes duration_s and returns a mixed, normalized
np.ndarray ready to write via scipy.io.wavfile. All are LOOPABLE beds,
not full compositions with a beginning/middle/end -- they're meant to
sit under narration, so they stay texturally consistent throughout
rather than building to a climax.
"""
import numpy as np
from scipy.io import wavfile

from lib.audio_synth import (
    SAMPLE_RATE, sine_wave, square_wave, saw_wave, triangle_wave,
    white_noise, adsr_envelope, lowpass_filter, mix, concat_with_crossfade,
)

_NOTE_OFFSETS = {
    'C': -9, 'C#': -8, 'D': -7, 'D#': -6, 'E': -5, 'F': -4,
    'F#': -3, 'G': -2, 'G#': -1, 'A': 0, 'A#': 1, 'B': 2,
}


def note_freq(note: str, octave: int) -> float:
    """Equal-temperament frequency for a note name + octave, A4=440Hz.
    Verified against standard reference values (C4=261.63Hz, A4=440Hz,
    E3=164.81Hz) before use."""
    n = _NOTE_OFFSETS[note] + (octave - 4) * 12
    return 440.0 * (2 ** (n / 12))


def _repeat_to_length(wave: np.ndarray, target_samples: int, crossfade_s: float = 0.08) -> np.ndarray:
    """Loops a short bed to fill the target duration, crossfading each
    seam so it doesn't click.

    concat_with_crossfade shortens the result by ~crossfade_s at every
    seam (overlapping regions are summed, not appended), so naively
    computing reps = ceil(target/len(wave)) undercounts whenever there
    are many repetitions of a short unit -- confirmed: a 0.25s unit
    looped to 15s needs 60 reps / 59 seams, losing ~208k samples at
    0.08s crossfade, which is exactly the shortfall this fix addresses.
    Iteratively adds one more repetition at a time (cheap at these
    array sizes) until the crossfaded result actually reaches the
    target length, rather than solving the seam-loss algebra directly.
    """
    if len(wave) >= target_samples:
        return wave[:target_samples]

    reps = int(np.ceil(target_samples / len(wave)))
    looped = concat_with_crossfade(*([wave] * reps), crossfade_s=crossfade_s)
    while len(looped) < target_samples:
        reps += 1
        looped = concat_with_crossfade(*([wave] * reps), crossfade_s=crossfade_s)
    return looped[:target_samples]


def _chord_pad(freqs, duration_s, wave_fn=sine_wave, amplitude=0.15):
    """A held chord: sums several sine/triangle tones at once, one
    ADSR envelope over the whole thing so it swells in and fades out
    rather than clicking on/off."""
    layers = [wave_fn(f, duration_s, amplitude) for f in freqs]
    chord = mix(*layers)
    return adsr_envelope(chord, attack=duration_s * 0.15, decay=duration_s * 0.1,
                          sustain=0.8, release=duration_s * 0.25)


def _kick(duration_s=0.15, amplitude=0.6):
    """A low thump: a fast pitch-dropping sine burst, not a sample --
    genuinely synthesized, no drum sample library involved."""
    t = np.linspace(0, duration_s, int(SAMPLE_RATE * duration_s), endpoint=False)
    freq_sweep = 120 * np.exp(-t * 18)
    wave = amplitude * np.sin(2 * np.pi * np.cumsum(freq_sweep) / SAMPLE_RATE)
    return adsr_envelope(wave, attack=0.001, decay=0.05, sustain=0.0, release=0.08)


def _hat(duration_s=0.06, amplitude=0.15):
    """A short bright noise tick for a hi-hat-like accent."""
    n = white_noise(duration_s, amplitude)
    n = lowpass_filter(n, 9000)
    return adsr_envelope(n, attack=0.001, decay=0.02, sustain=0.0, release=0.03)


# ---------------------------------------------------------------------
# Five named styles
# ---------------------------------------------------------------------

def warm_acoustic(duration_s: float) -> np.ndarray:
    """field_guide / watercolor -- sparse, unhurried triangle-wave pad,
    soft chord changes, no percussion. Meant to sit quietly under
    narration, not compete with it."""
    bar_s = 4.0
    chords = [
        [note_freq('D', 3), note_freq('F#', 3), note_freq('A', 3)],
        [note_freq('G', 3), note_freq('B', 3), note_freq('D', 4)],
        [note_freq('A', 3), note_freq('C#', 4), note_freq('E', 4)],
        [note_freq('D', 3), note_freq('F#', 3), note_freq('A', 3)],
    ]
    bars = [_chord_pad(c, bar_s, wave_fn=triangle_wave, amplitude=0.12) for c in chords]
    bed = concat_with_crossfade(*bars, crossfade_s=0.3)
    total_samples = int(duration_s * SAMPLE_RATE)
    return _repeat_to_length(bed, total_samples)


def playful_light(duration_s: float) -> np.ndarray:
    """chalkboard -- light plucky triangle-wave arpeggio with a soft
    kick pulse underneath, 'aha' curiosity energy without being busy."""
    beat_s = 0.4
    notes = ['C', 'E', 'G', 'E'] * 2
    octaves = [5, 5, 5, 5, 5, 4, 5, 5]
    arp_notes = [
        adsr_envelope(triangle_wave(note_freq(n, o), beat_s * 0.8, 0.18),
                      attack=0.005, decay=0.05, sustain=0.3, release=0.15)
        for n, o in zip(notes, octaves)
    ]
    arp_bar = concat_with_crossfade(*arp_notes, crossfade_s=0.01)
    kick_pattern = concat_with_crossfade(
        _kick(0.1, 0.35), np.zeros(int(beat_s * 2 * SAMPLE_RATE) - len(_kick(0.1, 0.35))),
        crossfade_s=0.0,
    )
    bed_bar = mix(arp_bar, _repeat_to_length(kick_pattern, len(arp_bar)))
    total_samples = int(duration_s * SAMPLE_RATE)
    return _repeat_to_length(bed_bar, total_samples)


def minimal_pulse(duration_s: float) -> np.ndarray:
    """blueprint -- precise, measured single-note synth pulse, no
    melodic swell, reads as 'counting' rather than 'singing'."""
    pulse_s = 0.25
    freq = note_freq('C', 3)
    one_pulse = adsr_envelope(saw_wave(freq, pulse_s * 0.6, 0.2),
                               attack=0.005, decay=0.03, sustain=0.4, release=0.1)
    one_pulse = lowpass_filter(one_pulse, 1200)
    gap = np.zeros(int(pulse_s * SAMPLE_RATE) - len(one_pulse))
    unit = np.concatenate([one_pulse, gap])
    total_samples = int(duration_s * SAMPLE_RATE)
    return _repeat_to_length(unit, total_samples)


def synth_drive(duration_s: float) -> np.ndarray:
    """neonnoir -- driving synthwave-adjacent bassline with a simple
    2-note hook, forward momentum without full dance-track energy."""
    beat_s = 0.3
    bass_notes = [('A', 2), ('A', 2), ('E', 2), ('G', 2)] * 2
    bass_line = concat_with_crossfade(*[
        adsr_envelope(lowpass_filter(saw_wave(note_freq(n, o), beat_s * 0.9, 0.25), 700),
                      attack=0.005, decay=0.08, sustain=0.5, release=0.15)
        for n, o in bass_notes
    ], crossfade_s=0.01)
    hook_notes = [('E', 4), ('G', 4)] * 4
    hook = concat_with_crossfade(*[
        adsr_envelope(square_wave(note_freq(n, o), beat_s * 0.4, 0.08),
                      attack=0.01, decay=0.05, sustain=0.3, release=0.1)
        for n, o in hook_notes
    ], crossfade_s=0.01)
    bed_bar = mix(bass_line, _repeat_to_length(hook, len(bass_line)))
    total_samples = int(duration_s * SAMPLE_RATE)
    return _repeat_to_length(bed_bar, total_samples)


def ambient_swell(duration_s: float) -> np.ndarray:
    """observatory -- slow-swelling ambient pad, long attack/release,
    scale-and-awe register, no rhythm at all."""
    bar_s = 8.0
    chords = [
        [note_freq('D', 3), note_freq('A', 3), note_freq('D', 4)],
        [note_freq('F', 3), note_freq('A', 3), note_freq('C', 4)],
    ]
    bars = [_chord_pad(c, bar_s, wave_fn=sine_wave, amplitude=0.1) for c in chords]
    bed = concat_with_crossfade(*bars, crossfade_s=1.0)
    total_samples = int(duration_s * SAMPLE_RATE)
    return _repeat_to_length(bed, total_samples)


STYLES = {
    "warm_acoustic": warm_acoustic,
    "playful_light": playful_light,
    "minimal_pulse": minimal_pulse,
    "synth_drive": synth_drive,
    "ambient_swell": ambient_swell,
}

# Maps each visual template_style key to a default music style, so
# run_one_video.py can look one up from the other without you having
# to specify both every time (still overridable).
TEMPLATE_TO_MUSIC = {
    "field_guide": "warm_acoustic",
    "watercolor": "warm_acoustic",
    "chalkboard": "playful_light",
    "blueprint": "minimal_pulse",
    "neonnoir": "synth_drive",
    "observatory": "ambient_swell",
}


def generate_music_bed(style: str, duration_s: float, output_path: str) -> str:
    """Generates duration_s seconds of the named style and writes it
    as a 16-bit PCM WAV to output_path. Raises KeyError with the valid
    options listed if style isn't recognized -- never silently falls
    back to a default style you didn't ask for."""
    if style not in STYLES:
        raise KeyError(f"Unknown music style '{style}'. Valid options: {list(STYLES.keys())}")
    wave = STYLES[style](duration_s)
    peak = np.max(np.abs(wave))
    if peak > 0:
        wave = wave / peak * 0.9  # leave headroom, avoid clipping
    pcm = (wave * 32767).astype(np.int16)
    wavfile.write(output_path, SAMPLE_RATE, pcm)
    return output_path
