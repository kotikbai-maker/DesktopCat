"""Генератор звуков и иконки для DesktopCat (запускается один раз при сборке).

Звуки синтезируются в «ASMR»-ключе: очень мягкая атака, тёплый низкий тембр,
дыхательная составляющая, лёгкая воздушная реверберация и никаких резких
высоких частот. Все WAV — моно 44.1 кГц 16 бит, чтобы одинаково звучать и в
Windows (winsound), и в Android (SoundPool).
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from palettes import PALETTES

SR = 44100
ASSETS = Path(__file__).resolve().parent / "assets"


def write_wav(path: Path, samples: np.ndarray) -> None:
    samples = np.clip(samples, -1.0, 1.0)
    pcm = (samples * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _band_noise(rng: np.random.Generator, n: int, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    """Цветной шум: сумма гауссовых пиков (центр Гц, ширина Гц, вес)."""
    noise = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    shape = np.zeros_like(freqs)
    for center, width, gain in peaks:
        shape += gain * np.exp(-0.5 * ((freqs - center) / width) ** 2)
    out = np.fft.irfft(np.fft.rfft(noise) * shape, n)
    peak = np.max(np.abs(out))
    return out / peak if peak > 1e-12 else out


def _soft_reverb(sig: np.ndarray, rng: np.random.Generator, *, decay: float = 0.20, mix: float = 0.15) -> np.ndarray:
    """Мягкая «подушечная» реверберация: короткий шумовой хвост, срезанный по верхам."""
    n = len(sig)
    tail_n = int(SR * decay * 3.2)
    t = np.arange(tail_n, dtype=np.float64) / SR
    ir = rng.standard_normal(tail_n) * np.exp(-t / decay)
    freqs = np.fft.rfftfreq(tail_n, 1.0 / SR)
    ir = np.fft.irfft(np.fft.rfft(ir) / np.sqrt(1.0 + (freqs / 1600.0) ** 4), tail_n)
    ir /= np.max(np.abs(ir)) + 1e-12
    size = n + tail_n - 1
    wet = np.fft.irfft(np.fft.rfft(sig, size) * np.fft.rfft(ir, size), size)[:n]
    wet /= np.max(np.abs(wet)) + 1e-12
    return sig + wet * mix * np.max(np.abs(sig))


def make_purr() -> np.ndarray:
    """Бесшовное ASMR-мурчание: глубокий рокот, вдох-выдох и тёплое «дыхание» (4 с)."""
    dur = 4.0
    fade = 0.30
    n = int(SR * (dur + fade))
    t = np.arange(n, dtype=np.float64) / SR

    # 25 Гц — ровно 100 циклов за 4 с, идеально для бесшовной петли
    f_pulse = 25.0
    phase = 2.0 * np.pi * f_pulse * t
    # Асимметричный «вдох-выдох»: мягче и глубже обычной косинусоиды
    pulse = (0.5 + 0.5 * np.cos(phase - 0.4)) ** 1.55
    pulse += 0.10 * (0.5 + 0.5 * np.cos(2.0 * phase - 0.9)) ** 2.0

    rng = np.random.default_rng(11)
    rumble = _band_noise(
        rng, n,
        [
            (58.0, 30.0, 1.00),
            (92.0, 42.0, 0.55),
            (150.0, 55.0, 0.22),
            (260.0, 90.0, 0.07),
        ],
    )
    # Едва слышное «дыхание» рядом с ухом — придаёт бархатистость
    air = _band_noise(
        rng, n,
        [
            (380.0, 140.0, 0.60),
            (820.0, 260.0, 0.40),
            (1600.0, 420.0, 0.18),
        ],
    )
    tone = (
        0.60 * np.sin(2.0 * np.pi * 37.5 * t)
        + 0.24 * np.sin(2.0 * np.pi * 62.5 * t + 0.5)
        + 0.08 * np.sin(2.0 * np.pi * 87.5 * t + 1.1)
    )
    breath = 0.55 + 0.45 * np.cos(2.0 * np.pi * t / dur - 0.6)  # 1 медленный вдох-выдох
    body = pulse * (0.88 * rumble + 0.50 * tone)
    whisper = air * (0.10 + 0.14 * breath) * (0.55 + 0.45 * pulse)
    sig = body + whisper

    # Бесшовная склейка петли: конец плавно перетекает в начало
    end = int(SR * dur)
    f = int(SR * fade)
    out = sig[:end].copy()
    w = np.linspace(0.0, np.pi / 2.0, f)
    out[:f] = sig[:f] * np.sin(w) + sig[end:end + f] * np.cos(w)

    out -= out.mean()
    out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 0.62)
    out = out / np.max(np.abs(out)) * 0.24
    return out


def make_meow(
    dur: float,
    f0_points: list[float],
    f1_points: list[float],
    f2_points: list[float],
    *,
    seed: int = 1,
    rough: float = 0.0,
    breath: float = 0.09,
    peak: float = 0.24,
    reverb_mix: float = 0.18,
) -> np.ndarray:
    """Мягкое «мяу» в ASMR-ключе: шёпотная атака, тёплые гармоники, «подушечный» хвост."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    xs = np.linspace(0.0, 1.0, len(f0_points))

    f0 = np.interp(u, xs, f0_points)
    # Лёгкое нежное вибрато, появляется после мягкой атаки
    vibrato = 1.0 + 0.010 * np.sin(2.0 * np.pi * 5.0 * t + 0.4) * np.clip((u - 0.16) * 4.2, 0.0, 1.0)
    f0 = f0 * vibrato
    f0 = f0 * np.where(u > 0.86, 1.0 - 0.10 * (u - 0.86) / 0.14, 1.0)

    F1 = np.interp(u, xs, f1_points)
    F2 = np.interp(u, xs, f2_points)
    phase = np.cumsum(f0) / SR

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 13):
        fk = k * f0
        amp_h = 1.0 / (k ** 1.55)
        form = (
            1.0
            + 2.1 * np.exp(-0.5 * ((fk - F1) / 290.0) ** 2)
            + 0.50 * np.exp(-0.5 * ((fk - F2) / 420.0) ** 2)
        )
        form /= 1.0 + (fk / 1900.0) ** 2
        sig += amp_h * form * np.sin(2.0 * np.pi * k * phase + k * 0.30)

    # Мягкая атака «из подушки»: 110 мс, затем плавный спад
    env = np.ones(n, dtype=np.float64)
    a = max(1, int(0.11 * SR))
    env[:a] = np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, a)) ** 2
    r0 = min(n - 1, int(0.50 * n))
    env[r0:] = np.linspace(1.0, 0.0, n - r0) ** 1.9
    env *= 0.70 + 0.30 * np.sin(np.pi * u) ** 0.9

    if rough > 0.0:
        env *= 1.0 + rough * np.exp(-u * 12.0) * np.sin(2.0 * np.pi * 27.0 * t)

    sig *= env
    sig /= np.max(np.abs(sig)) + 1e-9

    # Дыхание: шёпотный выдох сквозь форму «мяу» + мягкий придыхательный шум
    rng = np.random.default_rng(seed)
    f1_env = np.interp(u, xs, f1_points) + 300.0
    breath_band = _band_noise(
        rng, n,
        [
            (650.0, 260.0, 0.55),
            (1500.0, 420.0, 0.40),
            (2900.0, 600.0, 0.18),
            (4800.0, 900.0, 0.06),
        ],
    )
    onset = np.exp(-u * 9.0) * 0.65 + 0.35
    sig = sig + breath_band * env * onset * (breath * 3.2)
    # Едва уловимое «м» в самом начале (губная мягкая атака)
    sig[: int(0.045 * SR)] *= np.linspace(0.55, 1.0, int(0.045 * SR))

    # Тёплый срез верхов
    freqs_full = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(sig)
    spec *= 1.0 / np.sqrt(1.0 + (freqs_full / 1700.0) ** 4)
    sig = np.fft.irfft(spec, n)

    sig = _soft_reverb(sig, rng, decay=0.17, mix=reverb_mix)

    sig -= sig.mean()
    sig = np.tanh(sig / (np.max(np.abs(sig)) + 1e-9) * 0.66)
    sig = sig / np.max(np.abs(sig)) * peak
    # Плавные края, чтобы не было щелчков
    edge = min(n // 6, int(0.012 * SR))
    sig[:edge] *= np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, edge)) ** 2
    sig[-edge:] *= np.cos(0.5 * np.pi * np.linspace(0.0, 1.0, edge)) ** 2
    return sig


def make_mrrp() -> np.ndarray:
    """Короткое бархатное «мррр» при взятии на руки (0.34 с)."""
    dur = 0.34
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    xs = [0.0, 0.30, 0.68, 1.0]

    f0 = np.interp(u, xs, [290.0, 430.0, 470.0, 360.0])
    f0 *= 1.0 + 0.050 * np.sin(2.0 * np.pi * 24.0 * t) * np.sin(np.pi * u) ** 0.5
    F1 = np.interp(u, xs, [620.0, 860.0, 920.0, 700.0])
    F2 = np.interp(u, xs, [1650.0, 2100.0, 2250.0, 1800.0])
    phase = np.cumsum(f0) / SR

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 10):
        fk = k * f0
        amp_h = 1.0 / (k ** 1.60)
        form = (
            1.0
            + 1.9 * np.exp(-0.5 * ((fk - F1) / 260.0) ** 2)
            + 0.38 * np.exp(-0.5 * ((fk - F2) / 380.0) ** 2)
        )
        form /= 1.0 + (fk / 1850.0) ** 2
        sig += amp_h * form * np.sin(2.0 * np.pi * k * phase + k * 0.25)

    env = np.sin(np.pi * np.clip(u * 1.04, 0.0, 1.0)) ** 1.05
    env *= 0.70 + 0.30 * np.sin(np.pi * np.clip(u * 1.14, 0.0, 1.0)) ** 1.2
    sig *= env
    sig /= np.max(np.abs(sig)) + 1e-9

    rng = np.random.default_rng(7)
    breath_band = _band_noise(
        rng, n,
        [
            (700.0, 260.0, 0.55),
            (1700.0, 420.0, 0.35),
            (3400.0, 700.0, 0.12),
        ],
    )
    sig = sig + breath_band * env * 0.24

    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    sig = np.fft.irfft(np.fft.rfft(sig) / np.sqrt(1.0 + (freqs / 1650.0) ** 4), n)
    sig = _soft_reverb(sig, rng, decay=0.13, mix=0.16)
    sig -= sig.mean()
    sig = np.tanh(sig / (np.max(np.abs(sig)) + 1e-9) * 0.66)
    sig = sig / np.max(np.abs(sig)) * 0.22
    edge = max(1, int(0.018 * SR))
    sig[:edge] *= np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, edge)) ** 2
    sig[-edge:] *= np.cos(0.5 * np.pi * np.linspace(0.0, 1.0, edge)) ** 2
    return sig


def make_icon(path: Path) -> None:
    """Иконка приложения: мордочка рыжего котика на розовом фоне."""
    pal = PALETTES["ginger"]
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Фон — скруглённый квадрат с градиентом
    bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bg)
    for y in range(S):
        k = y / (S - 1)
        r = 255
        g = int(226 + (196 - 226) * k)
        b = int(236 + (214 - 236) * k)
        bd.line([(0, y), (S, y)], fill=(r, g, b, 255))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=210, fill=255)
    img.paste(bg, (0, 0), mask)
    d.rounded_rectangle([40, 40, S - 40, S - 40], radius=210, outline=(91, 58, 37, 255), width=18)

    outline = pal["outline"]
    body = pal["body"]

    # Уши
    for pts in (
        [(248, 430), (300, 190), (470, 350)],
        [(776, 430), (724, 190), (554, 350)],
    ):
        d.polygon(pts, fill=body, outline=outline)
        d.line(pts + [pts[0]], fill=outline, width=20, joint="curve")
    d.polygon([(306, 370), (330, 250), (420, 330)], fill=pal["ear_inner"])
    d.polygon([(718, 370), (694, 250), (604, 330)], fill=pal["ear_inner"])

    # Голова
    d.ellipse([170, 280, 854, 860], fill=body, outline=outline, width=22)

    # Полоски
    for x1, y1, x2, y2 in ((512, 330, 512, 430), (430, 355, 462, 440), (594, 355, 562, 440)):
        d.line([(x1, y1), (x2, y2)], fill=pal["stripe"], width=42)
        d.ellipse([x1 - 21, y1 - 21, x1 + 21, y1 + 21], fill=pal["stripe"])

    # Глаза
    for cx in (382, 642):
        d.ellipse([cx - 82, 492, cx + 82, 672], fill=pal["eye_left"], outline=outline, width=20)
        d.ellipse([cx - 30, 510, cx + 30, 660], fill=(31, 26, 32, 255))
        d.ellipse([cx - 46, 512, cx - 8, 550], fill=(255, 255, 255, 240))
        d.ellipse([cx + 16, 610, cx + 34, 628], fill=(255, 255, 255, 200))

    # Мордочка
    d.ellipse([352, 610, 672, 790], fill=pal["belly"])
    d.polygon([(470, 642), (554, 642), (512, 702)], fill=pal["nose"], outline=outline)
    d.line([(512, 642), (554, 642), (512, 702), (470, 642)], fill=outline, width=14, joint="curve")
    d.arc([430, 690, 512, 770], start=0, end=110, fill=outline, width=16)
    d.arc([512, 690, 594, 770], start=70, end=180, fill=outline, width=16)
    # Румянец
    d.ellipse([220, 650, 320, 700], fill=pal["blush"])
    d.ellipse([704, 650, 804, 700], fill=pal["blush"])
    # Усы
    for y1, y2 in ((670, 620), (705, 705), (740, 790)):
        d.line([(300, y1), (120, y2)], fill=outline, width=12)
        d.line([(724, y1), (904, y2)], fill=outline, width=12)

    img = img.resize((256, 256), Image.LANCZOS)
    img.save(path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    img.save(path.with_suffix(".png"))


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)

    purr = make_purr()
    write_wav(ASSETS / "purr.wav", purr)

    write_wav(ASSETS / "mrrp.wav", make_mrrp())

    meows = {
        "meow1.wav": make_meow(
            0.62,
            [430, 590, 690, 620, 480],
            [740, 1020, 1240, 1010, 720],
            [1850, 2150, 2300, 2050, 1700],
            seed=1,
            rough=0.018,
            breath=0.10,
            peak=0.24,
        ),
        "meow2.wav": make_meow(
            0.50,
            [500, 700, 790, 720, 570],
            [860, 1140, 1300, 1080, 790],
            [1950, 2220, 2380, 2120, 1780],
            seed=2,
            rough=0.035,
            breath=0.12,
            peak=0.23,
        ),
        "meow3.wav": make_meow(
            0.74,
            [380, 550, 680, 620, 440],
            [740, 1040, 1260, 990, 690],
            [1950, 2260, 2450, 2160, 1720],
            seed=3,
            rough=0.10,
            breath=0.11,
            peak=0.25,
        ),
    }
    for name, data in meows.items():
        write_wav(ASSETS / name, data)

    make_icon(ASSETS / "icon.ico")

    for f in sorted(ASSETS.iterdir()):
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
