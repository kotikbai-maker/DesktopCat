"""Генератор звуков и иконки для DesktopCat (запускается один раз при сборке)."""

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


def make_purr() -> np.ndarray:
    """Мягкий бесшовный низкий рокот ~25 Гц (2.6 с)."""
    dur = 2.6
    fade = 0.18
    n = int(SR * (dur + fade))
    t = np.arange(n, dtype=np.float64) / SR

    f_pulse = 25.0  # 65 полных циклов за 2.6 с
    pulse = (0.5 + 0.5 * np.cos(2.0 * np.pi * f_pulse * t - 0.4)) ** 1.35

    rng = np.random.default_rng(11)
    noise = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    # Тёплый низкочастотный спектр без резких высоких призвуков
    shape = (
        1.00 * np.exp(-0.5 * ((freqs - 74.0) / 46.0) ** 2)
        + 0.30 * np.exp(-0.5 * ((freqs - 148.0) / 70.0) ** 2)
        + 0.04 * np.exp(-0.5 * ((freqs - 270.0) / 95.0) ** 2)
    )
    rumble = np.fft.irfft(np.fft.rfft(noise) * shape, n)
    rumble /= np.max(np.abs(rumble))

    tone = (
        0.58 * np.sin(2.0 * np.pi * 40.0 * t)
        + 0.20 * np.sin(2.0 * np.pi * 60.0 * t + 0.5)
        + 0.05 * np.sin(2.0 * np.pi * 80.0 * t + 1.1)
    )
    sig = pulse * (0.90 * rumble + 0.55 * tone)
    # Плавное «дыхание» котика за цикл
    sig *= 0.88 + 0.12 * np.cos(2.0 * np.pi * t / dur)

    # Бесшовная склейка петли: конец плавно перетекает в начало
    end = int(SR * dur)
    f = int(SR * fade)
    out = sig[:end].copy()
    w = np.linspace(0.0, np.pi / 2.0, f)
    out[:f] = sig[:f] * np.sin(w) + sig[end:end + f] * np.cos(w)

    out -= out.mean()
    out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 0.75)
    out = out / np.max(np.abs(out)) * 0.30
    return out


def make_meow(
    dur: float,
    f0_points: list[float],
    f1_points: list[float],
    f2_points: list[float],
    *,
    seed: int = 1,
    rough: float = 0.0,
    breath: float = 0.02,
    peak: float = 0.46,
) -> np.ndarray:
    """Мягкий синтез «мяу»: тёплые гармоники, плавная атака без резкости."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    xs = np.linspace(0.0, 1.0, len(f0_points))

    f0 = np.interp(u, xs, f0_points)
    vibrato = 1.0 + 0.008 * np.sin(2.0 * np.pi * 5.2 * t + 0.4) * np.clip((u - 0.14) * 4.5, 0.0, 1.0)
    f0 = f0 * vibrato
    f0 = f0 * np.where(u > 0.88, 1.0 - 0.09 * (u - 0.88) / 0.12, 1.0)

    F1 = np.interp(u, xs, f1_points)
    F2 = np.interp(u, xs, f2_points)
    phase = np.cumsum(f0) / SR

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 11):
        fk = k * f0
        amp_h = 1.0 / (k ** 1.40)
        form = (
            1.0
            + 2.0 * np.exp(-0.5 * ((fk - F1) / 270.0) ** 2)
            + 0.55 * np.exp(-0.5 * ((fk - F2) / 400.0) ** 2)
        )
        form /= 1.0 + (fk / 2400.0) ** 2
        sig += amp_h * form * np.sin(2.0 * np.pi * k * phase + k * 0.30)

    env = np.ones(n, dtype=np.float64)
    a = max(1, int(0.075 * SR))
    env[:a] = np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, a)) ** 2
    r0 = min(n - 1, int(0.58 * n))
    env[r0:] = np.linspace(1.0, 0.0, n - r0) ** 1.8
    env *= 0.74 + 0.26 * np.sin(np.pi * u) ** 0.9

    if rough > 0.0:
        env *= 1.0 + rough * np.exp(-u * 14.0) * np.sin(2.0 * np.pi * 29.0 * t)

    sig *= env

    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    noise = np.convolve(noise, np.ones(24) / 24.0, mode="same")
    sig += breath * noise * env * np.max(np.abs(sig))

    # Мягкий спад высоких частот
    freqs_full = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(sig)
    spec *= 1.0 / np.sqrt(1.0 + (freqs_full / 2000.0) ** 4)
    sig = np.fft.irfft(spec, n)

    sig -= sig.mean()
    sig = np.tanh(sig / (np.max(np.abs(sig)) + 1e-9) * 0.75)
    sig = sig / np.max(np.abs(sig)) * peak
    # Плавные края, чтобы не было щелчков
    edge = min(n // 8, int(0.006 * SR))
    sig[:edge] *= np.linspace(0.0, 1.0, edge) ** 1.4
    sig[-edge:] *= np.linspace(1.0, 0.0, edge) ** 1.4
    return sig


def make_mrrp() -> np.ndarray:
    """Короткое мягкое «мррр» при взятии котика на руки (0.24 с)."""
    dur = 0.24
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    xs = [0.0, 0.35, 0.7, 1.0]

    f0 = np.interp(u, xs, [330.0, 490.0, 520.0, 400.0])
    f0 *= 1.0 + 0.045 * np.sin(2.0 * np.pi * 27.0 * t)  # нежная трель
    F1 = np.interp(u, xs, [700.0, 950.0, 1000.0, 780.0])
    F2 = np.interp(u, xs, [1900.0, 2400.0, 2500.0, 2000.0])
    phase = np.cumsum(f0) / SR

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 9):
        fk = k * f0
        amp_h = 1.0 / (k ** 1.45)
        form = (
            1.0
            + 1.8 * np.exp(-0.5 * ((fk - F1) / 250.0) ** 2)
            + 0.40 * np.exp(-0.5 * ((fk - F2) / 360.0) ** 2)
        )
        form /= 1.0 + (fk / 2300.0) ** 2
        sig += amp_h * form * np.sin(2.0 * np.pi * k * phase + k * 0.25)

    env = np.sin(np.pi * np.clip(u * 1.04, 0.0, 1.0)) ** 0.85
    env *= 0.72 + 0.28 * np.sin(np.pi * np.clip(u * 1.15, 0.0, 1.0)) ** 1.2
    sig *= env

    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)
    noise = np.convolve(noise, np.ones(26) / 26.0, mode="same")
    sig += 0.02 * noise * env * np.max(np.abs(sig))

    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    sig = np.fft.irfft(np.fft.rfft(sig) / np.sqrt(1.0 + (freqs / 1900.0) ** 4), n)
    sig -= sig.mean()
    sig = np.tanh(sig / (np.max(np.abs(sig)) + 1e-9) * 0.75)
    sig = sig / np.max(np.abs(sig)) * 0.29
    edge = max(1, int(0.010 * SR))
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
        r = int(255 + (255 - 255) * k)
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
            0.48,
            [440, 610, 710, 610, 470],
            [760, 1060, 1280, 1020, 720],
            [1900, 2250, 2400, 2100, 1750],
            seed=1,
            rough=0.025,
            peak=0.32,
        ),
        "meow2.wav": make_meow(
            0.40,
            [520, 730, 820, 730, 580],
            [880, 1180, 1350, 1100, 800],
            [2000, 2300, 2450, 2150, 1800],
            seed=2,
            rough=0.05,
            breath=0.02,
            peak=0.30,
        ),
        "meow3.wav": make_meow(
            0.58,
            [380, 560, 700, 630, 440],
            [750, 1080, 1300, 1000, 690],
            [2000, 2350, 2550, 2200, 1750],
            seed=3,
            rough=0.13,
            breath=0.025,
            peak=0.32,
        ),
    }
    for name, data in meows.items():
        write_wav(ASSETS / name, data)

    make_icon(ASSETS / "icon.ico")

    for f in sorted(ASSETS.iterdir()):
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
