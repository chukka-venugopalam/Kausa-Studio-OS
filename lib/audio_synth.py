"""Pure-numpy audio synthesis primitives. Deliberately has ZERO dependency
on any audio playback library (no sounddevice/PortAudio/etc.) -- every
function here takes numbers in, returns a numpy array out, and can run
identically on a Windows dev machine or a headless Linux CI runner with
no audio hardware at all. This was a deliberate architecture decision:
an earlier candidate (the `algorhythm` package) had the same waveform
math but required system-level PortAudio just to *import* the module,
even when only its pure-math functions were needed -- that's a real,
permanent dependency cost for something these ~150 lines replace
directly.

Design mirrors algorhythm's API shape (sine_wave/square_wave/etc. take
freq, duration, amplitude and return a 1D np.ndarray) so it reads
familiarly, but nothing here touches real-time audio I/O.
"""
import numpy as np

SAMPLE_RATE = 44100


def _t(duration_s: float) -> np.ndarray:
    return np.linspace(0, duration_s, int(SAMPLE_RATE * duration_s), endpoint=False)


def sine_wave(freq: float, duration_s: float, amplitude: float = 0.5) -> np.ndarray:
    """Pure tone -- smooth, fundamental frequency only. Good for a
    flute-like lead or a soft pad base layer."""
    return amplitude * np.sin(2 * np.pi * freq * _t(duration_s))


def square_wave(freq: float, duration_s: float, amplitude: float = 0.5) -> np.ndarray:
    """Hollow, reedy tone -- odd harmonics only. Reads clarinet-like or
    retro/chiptune depending on how it's filtered afterward."""
    return amplitude * np.sign(np.sin(2 * np.pi * freq * _t(duration_s)))


def saw_wave(freq: float, duration_s: float, amplitude: float = 0.5) -> np.ndarray:
    """Bright, buzzy tone -- both odd and even harmonics. Good base for
    a synth bass or a driving lead."""
    t = _t(duration_s)
    return amplitude * (2 * (t * freq - np.floor(0.5 + t * freq)))


def triangle_wave(freq: float, duration_s: float, amplitude: float = 0.5) -> np.ndarray:
    """Softer than square, mellow. Good for a gentle melodic layer."""
    t = _t(duration_s)
    return amplitude * (2 * np.abs(2 * (t * freq - np.floor(0.5 + t * freq))) - 1)


def white_noise(duration_s: float, amplitude: float = 0.3) -> np.ndarray:
    """Broadband random signal -- the basis for percussion hits (snare/
    hi-hat) once shaped with a fast ADSR envelope."""
    return amplitude * (2 * np.random.random(int(SAMPLE_RATE * duration_s)) - 1)


def adsr_envelope(wave: np.ndarray, attack: float = 0.01, decay: float = 0.05,
                   sustain: float = 0.7, release: float = 0.1) -> np.ndarray:
    """Shapes amplitude over time: Attack -> Decay -> Sustain -> Release.
    Same parameter shape as algorhythm's version, reimplemented here with
    no dependency on it."""
    n = len(wave)
    a_n = int(attack * SAMPLE_RATE)
    d_n = int(decay * SAMPLE_RATE)
    r_n = int(release * SAMPLE_RATE)
    s_n = max(0, n - (a_n + d_n + r_n))
    if s_n == 0:
        r_n = max(0, n - (a_n + d_n))

    envelope = np.concatenate([
        np.linspace(0, 1, a_n, endpoint=False),
        np.linspace(1, sustain, d_n, endpoint=False),
        np.full(s_n, sustain),
        np.linspace(sustain, 0, r_n, endpoint=False),
    ])
    envelope = envelope[:n]
    if len(envelope) < n:
        envelope = np.pad(envelope, (0, n - len(envelope)))
    return wave * envelope


def lowpass_filter(wave: np.ndarray, cutoff_hz: float) -> np.ndarray:
    """Simple one-pole low-pass filter -- softens harsh high frequencies
    from square/saw waves. Not a precision audio-engineering filter,
    just enough to take the edge off for background music."""
    rc = 1.0 / (2 * np.pi * cutoff_hz)
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    filtered = np.zeros_like(wave)
    filtered[0] = wave[0]
    for i in range(1, len(wave)):
        filtered[i] = filtered[i - 1] + alpha * (wave[i] - filtered[i - 1])
    return filtered


def mix(*waves: np.ndarray) -> np.ndarray:
    """Sums multiple waves of possibly different lengths (pads shorter
    ones with silence), then normalizes so the mix never clips above 1.0."""
    max_len = max(len(w) for w in waves)
    padded = [np.pad(w, (0, max_len - len(w))) for w in waves]
    summed = np.sum(padded, axis=0)
    peak = np.max(np.abs(summed))
    if peak > 1.0:
        summed = summed / peak
    return summed


def concat_with_crossfade(*waves: np.ndarray, crossfade_s: float = 0.05) -> np.ndarray:
    """Joins waves end-to-end with a short crossfade at each seam, so
    looped patterns don't click."""
    if len(waves) == 1:
        return waves[0]
    fade_n = int(crossfade_s * SAMPLE_RATE)
    result = waves[0]
    for w in waves[1:]:
        fade_n_actual = min(fade_n, len(result), len(w))
        if fade_n_actual <= 0:
            result = np.concatenate([result, w])
            continue
        fade_out = np.linspace(1, 0, fade_n_actual)
        fade_in = np.linspace(0, 1, fade_n_actual)
        overlap = result[-fade_n_actual:] * fade_out + w[:fade_n_actual] * fade_in
        result = np.concatenate([result[:-fade_n_actual], overlap, w[fade_n_actual:]])
    return result
