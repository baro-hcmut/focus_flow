import ctypes
from ctypes import wintypes
import math
import os
import struct
import threading
import wave
import winsound

if __package__:
    from .config_manager import get_data_dir, get_resource_dir
    from .logger import get_logger
else:
    from config_manager import get_data_dir, get_resource_dir
    from logger import get_logger

_logger = get_logger("focus_flow.sound")

_sound_enabled = True
_sound_volume = 80
_state_lock = threading.Lock()

try:
    _winmm = ctypes.windll.winmm
    _winmm.waveOutSetVolume.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _winmm.waveOutSetVolume.restype = wintypes.UINT
except Exception as exc:
    _winmm = None
    _logger.debug("winmm.waveOutSetVolume unavailable: %s", exc)


def _get_bundled_sounds_dir() -> str:
    return os.path.join(get_resource_dir(), "sounds")


def _get_writable_sounds_dir() -> str:
    return os.path.join(get_data_dir(), "sounds")


def _resolve_sound_file(filename: str):
    bundled = os.path.join(_get_bundled_sounds_dir(), filename)
    if os.path.isfile(bundled):
        return bundled
    writable = os.path.join(_get_writable_sounds_dir(), filename)
    if os.path.isfile(writable):
        return writable
    return None


def _generate_sound(filepath: str, notes, duration: float = 1.7, sample_rate: int = 44100):
    num_samples = int(duration * sample_rate)
    with wave.open(filepath, "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        frames = bytearray()

        for i in range(num_samples):
            t = float(i) / sample_rate
            sample_val = 0.0
            for freq, start_t, note_dur, amp in notes:
                if start_t <= t < start_t + note_dur:
                    rel_t = t - start_t
                    envelope = math.sin(math.pi * min(1.0, rel_t / 0.04)) * math.exp(-3.5 * rel_t / note_dur)
                    sample_val += math.sin(2.0 * math.pi * freq * rel_t) * envelope * amp

            sample_val = max(-1.0, min(1.0, sample_val))
            sample_int = int(sample_val * 32767.0)
            frames.extend(struct.pack("<h", sample_int))
        wav.writeframes(frames)


def ensure_sounds():
    """Ensures notification WAVs exist, preferring bundled resources and falling back to writable data dir."""
    try:
        bundled_dir = _get_bundled_sounds_dir()
        bundled_break = os.path.join(bundled_dir, "break_start.wav")
        bundled_focus = os.path.join(bundled_dir, "focus_start.wav")
        if os.path.isfile(bundled_break) and os.path.isfile(bundled_focus):
            return bundled_dir

        writable_dir = _get_writable_sounds_dir()
        os.makedirs(writable_dir, exist_ok=True)

        if not os.path.isfile(bundled_break):
            break_file = os.path.join(writable_dir, "break_start.wav")
            if not os.path.isfile(break_file):
                _generate_sound(
                    break_file,
                    [
                        (698.46, 0.0, 0.7, 0.35),
                        (587.33, 0.22, 0.8, 0.35),
                        (440.00, 0.45, 1.2, 0.40),
                    ],
                    duration=1.7,
                )

        if not os.path.isfile(bundled_focus):
            focus_file = os.path.join(writable_dir, "focus_start.wav")
            if not os.path.isfile(focus_file):
                _generate_sound(
                    focus_file,
                    [
                        (523.25, 0.0, 0.5, 0.3),
                        (659.25, 0.16, 0.5, 0.3),
                        (783.99, 0.32, 0.6, 0.35),
                        (1046.50, 0.48, 1.1, 0.4),
                    ],
                    duration=1.7,
                )
        return writable_dir
    except Exception as exc:
        _logger.warning("Could not ensure sound files: %s", exc)
        return None


def set_sound_enabled(enabled: bool):
    """Enables or disables notification chimes."""
    global _sound_enabled
    with _state_lock:
        _sound_enabled = bool(enabled)
        is_enabled = _sound_enabled
    if not is_enabled:
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception as exc:
            _logger.debug("PlaySound purge failed: %s", exc)


def set_sound_volume(vol_pct):
    """Sets notification volume (0-100%) and updates system waveOut volume."""
    global _sound_volume
    try:
        pct = max(0, min(100, int(vol_pct)))
    except (TypeError, ValueError):
        pct = 80

    with _state_lock:
        _sound_volume = pct

    if _winmm is None:
        return
    try:
        vol_16 = int(65535 * (pct / 100.0))
        dw_volume = (vol_16 << 16) | (vol_16 & 0xFFFF)
        _winmm.waveOutSetVolume(0, dw_volume)
    except Exception as exc:
        _logger.debug("waveOutSetVolume failed: %s", exc)


def _should_play() -> bool:
    with _state_lock:
        return bool(_sound_enabled) and (_sound_volume > 0)


def _play_sound_async(filename: str, fallback_beep):
    if not _should_play():
        return

    def _run():
        if not _should_play():
            return
        ensure_sounds()
        if not _should_play():
            return
        path = _resolve_sound_file(filename)
        if path:
            try:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            except Exception as exc:
                _logger.debug("PlaySound failed for %s: %s", path, exc)
        if _should_play():
            try:
                winsound.MessageBeep(fallback_beep)
            except Exception as exc:
                _logger.debug("MessageBeep failed: %s", exc)

    threading.Thread(target=_run, daemon=True).start()


def play_break_sound():
    _play_sound_async("break_start.wav", winsound.MB_ICONASTERISK)


def play_focus_sound():
    _play_sound_async("focus_start.wav", winsound.MB_ICONEXCLAMATION)
