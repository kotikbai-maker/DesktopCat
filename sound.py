"""Звук: мурчание по кругу и «мяу» при прыжке (через winsound, без внешних зависимостей)."""

from __future__ import annotations

import random
import sys
from pathlib import Path

try:
    import winsound  # type: ignore
except ImportError:  # не Windows — звук просто отключается
    winsound = None


def assets_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")) / "assets"
    return Path(__file__).resolve().parent / "assets"


class SoundPlayer:
    def __init__(self, enabled: bool = True) -> None:
        self.base = assets_dir()
        self.purr_path = self.base / "purr.wav"
        self.mrrp_path = self.base / "mrrp.wav"
        self.meow_paths = sorted(self.base.glob("meow*.wav"))
        self.enabled = bool(enabled)
        self.purring = False
        self._last_meow: Path | None = None

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        if not self.enabled:
            self.stop_all()

    def start_purr(self) -> None:
        if not self.enabled or self.purring or winsound is None:
            return
        if not self.purr_path.exists():
            return
        try:
            winsound.PlaySound(
                str(self.purr_path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT,
            )
            self.purring = True
        except RuntimeError:
            self.purring = False

    def stop_purr(self) -> None:
        if not self.purring:
            return
        self.purring = False
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass

    def stop_all(self) -> None:
        self.purring = False
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass

    def play_mrrp(self) -> None:
        """Короткое мягкое «мррр» — котика взяли на руки."""
        if not self.enabled or winsound is None or not self.mrrp_path.exists():
            return
        self.purring = False
        try:
            winsound.PlaySound(None, 0)
            winsound.PlaySound(
                str(self.mrrp_path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except RuntimeError:
            pass

    def play_meow(self) -> None:
        if not self.enabled or winsound is None:
            return
        choices = [p for p in self.meow_paths if p != self._last_meow] or self.meow_paths
        if not choices:
            return
        path = random.choice(choices)
        self._last_meow = path
        self.purring = False
        try:
            winsound.PlaySound(None, 0)
            winsound.PlaySound(
                str(path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except RuntimeError:
            pass
