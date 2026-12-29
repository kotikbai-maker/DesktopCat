"""Ритм музыки на устройстве: захват системного звука (WASAPI loopback) и детектор бита.

Поток ``MusicListener`` слушает то, что играет на выходе по умолчанию (любой плеер,
браузер, видео), считает низкочастотную энергию и ловит удары. ``BeatState`` —
потокобезопасный снимок состояния, который виджет котика читает на каждом кадре.
"""

from __future__ import annotations

import collections
import statistics
import threading
import time

import numpy as np

# Диапазон баса для удара: бочка, бас-гитара, низ синтезатора.
BASS_LO_HZ = 35.0
BASS_HI_HZ = 190.0
# Минимальный интервал между ударами, с (не чаще ~350 BPM).
MIN_BEAT_GAP = 0.17
# Порог громкости: тишина и шёпот системы не считаются музыкой (RMS 16-битного сигнала).
LEVEL_GATE = 0.0045


class BeatState:
    """Снимок для UI: обновляется из аудиопотока, читается из GUI-потока."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.beat_id = 0
        self.last_beat = -100.0
        self.bpm = 0.0
        self.strength = 0.0
        self.level = 0.0
        self.listening = False

    def snapshot(self) -> tuple[int, float, float, float, float]:
        with self._lock:
            return self.beat_id, self.last_beat, self.bpm, self.strength, self.level

    def reset(self) -> None:
        with self._lock:
            self.beat_id = 0
            self.last_beat = -100.0
            self.bpm = 0.0
            self.strength = 0.0
            self.level = 0.0
            self.listening = False

    def _update(self, *, beat_id: int, last_beat: float, bpm: float,
                strength: float, level: float, listening: bool) -> None:
        with self._lock:
            self.beat_id = beat_id
            self.last_beat = last_beat
            self.bpm = bpm
            self.strength = strength
            self.level = level
            self.listening = listening


class BeatDetector:
    """Потоковый детектор ударов по низкочастотной энергии (FFT 2048, шаг 1024)."""

    def __init__(self, sample_rate: int) -> None:
        self.sr = float(sample_rate)
        self.fft_size = 2048
        self.hop = 1024
        self._window = np.hanning(self.fft_size).astype(np.float32)
        freqs = np.fft.rfftfreq(self.fft_size, 1.0 / self.sr)
        mask = (freqs >= BASS_LO_HZ) & (freqs <= BASS_HI_HZ)
        if not mask.any():
            mask = np.ones_like(freqs, dtype=bool)
        self._mask = mask
        self._buf = np.zeros(self.fft_size, dtype=np.float32)
        self._filled = 0
        # История басовой энергии за ~1 секунду (43 блока * 21 мс).
        self._history: collections.deque[float] = collections.deque(maxlen=43)
        self._intervals: collections.deque[float] = collections.deque(maxlen=10)
        self._last_beat = -100.0
        self._level = 0.0
        self._bpm = 0.0
        self._strength = 0.0
        self._last_energy = 0.0

    def process(self, mono: np.ndarray, now: float) -> bool:
        """Скармливает моно-блок float32 (-1..1). Возвращает True в момент удара."""
        n = mono.shape[0]
        if n == 0:
            return False

        # RMS всего блока — громкость и гейт тишины.
        rms = float(np.sqrt(np.mean(mono.astype(np.float32) ** 2)))
        a = 0.30 if rms > self._level else 0.12
        self._level += (rms - self._level) * a

        # Сдвигаем окно 2048 и берём новый кадр, когда накопили шаг 1024.
        if n >= self.fft_size:
            self._buf[:] = mono[-self.fft_size:]
            self._filled = self.fft_size
        else:
            self._buf[:-n] = self._buf[n:]
            self._buf[-n:] = mono
            self._filled = min(self.fft_size, self._filled + n)

        if self._filled < self.fft_size:
            return False
        self._filled = self.fft_size - self.hop

        spectrum = np.fft.rfft(self._buf * self._window)
        power = (spectrum.real ** 2 + spectrum.imag ** 2).astype(np.float64)
        bass = float(power[self._mask].sum()) / (self.fft_size * self.fft_size)
        self._last_energy = bass

        beat = False
        if len(self._history) >= 10 and self._level > LEVEL_GATE:
            arr = np.fromiter(self._history, dtype=np.float64)
            mean = float(arr.mean())
            std = float(arr.std())
            # Удар: резкий всплеск низа над средним за последнюю секунду.
            if bass > mean * 1.32 + 1e-9 and bass - mean > max(0.35 * std, 1e-7):
                if now - self._last_beat >= MIN_BEAT_GAP:
                    beat = True
                    if self._last_beat > 0.0:
                        dt = now - self._last_beat
                        if 0.25 <= dt <= 1.0:
                            self._intervals.append(dt)
                    ratio = bass / max(mean, 1e-9)
                    self._strength = max(0.0, min(1.0, (ratio - 1.0) / 1.6))
                    self._last_beat = now
                    if len(self._intervals) >= 3:
                        med = statistics.median(self._intervals)
                        if 55.0 <= 60.0 / med <= 190.0:
                            self._bpm = 60.0 / med
        self._history.append(bass)
        return beat

    @property
    def level(self) -> float:
        return self._level

    @property
    def bpm(self) -> float:
        return self._bpm

    @property
    def strength(self) -> float:
        return self._strength

    @property
    def last_beat(self) -> float:
        return self._last_beat

    @property
    def bass_energy(self) -> float:
        return self._last_energy


class MusicListener:
    """Фоновый поток: WASAPI loopback -> BeatDetector -> BeatState."""

    def __init__(self) -> None:
        self.state = BeatState()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="DesktopCatMusic", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.5)
        self._thread = None
        self.state.reset()

    def _run(self) -> None:
        try:
            import pyaudiowpatch as pyaudio
        except Exception:
            return

        detector: BeatDetector | None = None
        beat_id = 0
        last_publish = 0.0
        while not self._stop.is_set():
            pa = None
            stream = None
            try:
                pa = pyaudio.PyAudio()
                device = pa.get_default_wasapi_loopback()
                channels = max(1, min(2, int(device.get("maxInputChannels", 2))))
                rate = int(round(float(device.get("defaultSampleRate", 48000.0))))
                if rate <= 0:
                    rate = 48000
                detector = BeatDetector(rate)
                stream = pa.open(
                    format=pyaudio.paInt16,
                    channels=channels,
                    rate=rate,
                    frames_per_buffer=1024,
                    input=True,
                    input_device_index=int(device["index"]),
                )
                self.state._update(beat_id=beat_id, last_beat=-100.0, bpm=0.0,
                                   strength=0.0, level=0.0, listening=True)
                while not self._stop.is_set():
                    try:
                        raw = stream.read(1024, exception_on_overflow=False)
                    except Exception:
                        break
                    if not raw:
                        continue
                    samples = np.frombuffer(raw, dtype=np.int16)
                    usable = (samples.shape[0] // channels) * channels
                    if usable == 0:
                        continue
                    mono = samples[:usable].reshape(-1, channels).mean(axis=1).astype(np.float32) / 32768.0
                    now = time.perf_counter()
                    if detector.process(mono, now):
                        beat_id += 1
                    if now - last_publish >= 0.05:
                        last_publish = now
                        self.state._update(
                            beat_id=beat_id,
                            last_beat=detector.last_beat,
                            bpm=detector.bpm,
                            strength=detector.strength,
                            level=detector.level,
                            listening=True,
                        )
                self.state._update(beat_id=beat_id, last_beat=detector.last_beat,
                                   bpm=detector.bpm, strength=detector.strength,
                                   level=0.0, listening=False)
            except Exception:
                self.state._update(beat_id=beat_id, last_beat=-100.0, bpm=0.0,
                                   strength=0.0, level=0.0, listening=False)
                # Нет устройства/его отключили — ждём и пробуем снова, пока слушаем.
                if self._stop.wait(4.0):
                    break
            finally:
                if stream is not None:
                    try:
                        stream.stop_stream()
                        stream.close()
                    except Exception:
                        pass
                if pa is not None:
                    try:
                        pa.terminate()
                    except Exception:
                        pass
