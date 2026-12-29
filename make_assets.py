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
    """Бесшовный низкий рокот ~27.5 Гц с шумовой текстурой (2.4 с)."""
    dur = 2.4
    fade = 0.14
    n = int(SR * (dur + fade))
    t = np.arange(n, dtype=np.float64) / SR

    f_pulse = 27.5  # 66 полных циклов за 2.4 с
    pulse = (0.5 + 0.5 * np.cos(2.0 * np.pi * f_pulse * t - 0.35)) ** 2.1

    rng = np.random.default_rng(11)
    noise = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    shape = (
        np.exp(-0.5 * ((freqs - 150.0) / 140.0) ** 2)
        + 0.35 * np.exp(-0.5 * ((freqs - 420.0) / 180.0) ** 2)
        + 0.08 * np.exp(-0.5 * ((freqs - 900.0) / 260.0) ** 2)
    )
    rumble = np.fft.irfft(np.fft.rfft(noise) * shape, n)
    rumble /= np.max(np.abs(rumble))

    tone = (
        0.45 * np.sin(2.0 * np.pi * 55.0 * t)
        + 0.22 * np.sin(2.0 * np.pi * 82.5 * t + 0.5)
        + 0.10 * np.sin(2.0 * np.pi * 110.0 * t + 1.1)
    )
    sig = pulse * (0.85 * rumble + 0.55 * tone)
    sig *= 0.9 + 0.1 * np.cos(2.0 * np.pi * t / dur)

    # Бесшовная склейка петли: конец плавно перетекает в начало
    end = int(SR * dur)
    f = int(SR * fade)
    out = sig[:end].copy()
    w = np.linspace(0.0, np.pi / 2.0, f)
    out[:f] = sig[:f] * np.sin(w) + sig[end:end + f] * np.cos(w)

    out -= out.mean()
    out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 1.1)
    out = out / np.max(np.abs(out)) * 0.62
    return out


def make_meow(
    dur: float,
    f0_points: list[float],
    f1_points: list[float],
    f2_points: list[float],
    *,
    seed: int = 1,
    rough: float = 0.0,
    breath: float = 0.035,
    peak: float = 0.82,
) -> np.ndarray:
    """Синтез «мяу»: гармонический источник с глиссандо и формантами."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    xs = np.linspace(0.0, 1.0, len(f0_points))

    f0 = np.interp(u, xs, f0_points)
    vibrato = 1.0 + 0.018 * np.sin(2.0 * np.pi * 6.5 * t + 0.3) * np.clip((u - 0.12) * 5.0, 0.0, 1.0)
    f0 = f0 * vibrato
    f0 = f0 * np.where(u > 0.86, 1.0 - 0.16 * (u - 0.86) / 0.14, 1.0)

    F1 = np.interp(u, xs, f1_points)
    F2 = np.interp(u, xs, f2_points)
    phase = np.cumsum(f0) / SR

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 15):
        fk = k * f0
        amp_h = 1.0 / (k ** 0.95)
        form = (
            1.0
            + 3.0 * np.exp(-0.5 * ((fk - F1) / 270.0) ** 2)
            + 1.6 * np.exp(-0.5 * ((fk - F2) / 430.0) ** 2)
        )
        form /= 1.0 + (fk / 5200.0) ** 2
        sig += amp_h * form * np.sin(2.0 * np.pi * k * phase + k * 0.35)

    env = np.ones(n, dtype=np.float64)
    a = max(1, int(0.028 * SR))
    env[:a] = np.linspace(0.0, 1.0, a) ** 1.4
    r0 = min(n - 1, int(0.70 * n))
    env[r0:] = np.linspace(1.0, 0.0, n - r0) ** 1.7
    env *= 0.78 + 0.22 * np.sin(np.pi * u) ** 0.8

    if rough > 0.0:
        env *= 1.0 + rough * np.exp(-u * 16.0) * np.sin(2.0 * np.pi * 33.0 * t)

    sig *= env

    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    noise = np.convolve(noise, np.ones(6) / 6.0, mode="same")
    sig += breath * noise * env * np.max(np.abs(sig))

    sig -= sig.mean()
    sig = np.tanh(sig / (np.max(np.abs(sig)) + 1e-9) * 1.2)
    sig = sig / np.max(np.abs(sig)) * peak
    # Плавные края, чтобы не было щелчков
    edge = min(n // 8, int(0.004 * SR))
    sig[:edge] *= np.linspace(0.0, 1.0, edge)
    sig[-edge:] *= np.linspace(1.0, 0.0, edge)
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

    meows = {
        "meow1.wav": make_meow(
            0.48,
            [520, 760, 900, 760, 560],
            [900, 1300, 1600, 1200, 800],
            [2500, 3000, 3300, 2800, 2200],
            seed=1,
            rough=0.04,
        ),
        "meow2.wav": make_meow(
            0.38,
            [650, 950, 1050, 900, 700],
            [1000, 1400, 1700, 1300, 900],
            [2700, 3200, 3500, 2900, 2300],
            seed=2,
            rough=0.10,
            breath=0.05,
            peak=0.85,
        ),
        "meow3.wav": make_meow(
            0.58,
            [430, 640, 800, 720, 500],
            [850, 1250, 1500, 1150, 780],
            [2400, 2900, 3200, 2700, 2100],
            seed=3,
            rough=0.24,
            breath=0.06,
        ),
    }
    for name, data in meows.items():
        write_wav(ASSETS / name, data)

    make_icon(ASSETS / "icon.ico")

    for f in sorted(ASSETS.iterdir()):
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
