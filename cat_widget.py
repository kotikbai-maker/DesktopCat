"""Виджет котика: прозрачное окно поверх рабочего стола, анимация, глажка, прыжки и переноска."""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from cat_render import WIDGET_H, WIDGET_W, draw_cat
from palettes import PALETTES
from sound import SoundPlayer

# Порог «резкого рывка» мышью при переноске (пикселей в секунду): котик срывается
# и падает с сальто, если дёрнуть мышь слишком резко.
SLIP_SPEED = 4500.0
# Минимальная высота над полом, с которой отпущенный котик делает сальто.
FLIP_MIN_HEIGHT = 40.0
# Насколько нужно потянуть вверх, чтобы взять котика на руки вместо глажки.
PICKUP_UP = 14.0

MENU_STYLE = """
QMenu {
    background-color: #FFF9FB;
    border: 1px solid #E7C9D3;
    border-radius: 10px;
    padding: 6px;
    font: 10pt "Segoe UI";
    color: #3D2B2B;
}
QMenu::item {
    padding: 6px 24px 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #FFE2EC;
}
QMenu::item:disabled {
    color: #B9A6AC;
}
QMenu::separator {
    height: 1px;
    background: #EED4DC;
    margin: 4px 8px;
}
"""


class CatWidget(QWidget):
    settings_requested = Signal()
    sound_set_requested = Signal(bool)
    dance_set_requested = Signal(bool)
    reset_position_requested = Signal()
    quit_requested = Signal()
    position_settled = Signal()

    def __init__(self, palette_id: str, sound: SoundPlayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.sound = sound
        self.palette_id = palette_id
        self.pal = PALETTES.get(palette_id, PALETTES["ginger"])

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(WIDGET_W, WIDGET_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(
            "Зажмите и двигайте мышью — погладить. Клик — котик отпрыгнет.\n"
            "Потяните вверх — взять на руки; отпустите повыше — сальто и возвращение вниз."
        )

        now = time.perf_counter()
        self.start_time = now
        self.last_tick = now
        self.t = 0.0

        # Эмоции
        self.happy = 0.0
        self.startle = 0.0
        self.petting = False
        self.happy_until = 0.0
        self.tail_angle = 0.0
        self.last_pet_pos = QPointF(130, 140)

        # Сон/моргание/уши (уши дёргаются независимо, иногда моргает дважды)
        self.next_blink = 1.8
        self.blink_start = -10.0
        self.blink_queue = 0
        self.next_twitch_l = 2.2
        self.twitch_l_start = -10.0
        self.next_twitch_r = 3.8
        self.twitch_r_start = -10.0
        self.head_tilt = 0.0
        self.purr = 0.0
        self.next_idle_sparkle = 2.4
        self.sparkles: list[dict] = []

        # Нажатие/глажка/клик
        self.pressed = False
        self.press_on_cat = False
        self.press_pos = QPointF()
        self.last_pos = QPointF()
        self.press_time = 0.0
        self.moved_dist = 0.0
        self.pet_activated = False

        # Прыжок от клика
        self.jump_active = False
        self.jump: dict | None = None
        self.jump_progress = 0.0
        self.landed_at = -10.0

        # Переноска, болтающиеся лапки и сальто
        self.dragging = False
        self.drag_grab = QPointF()
        self.drag_started_at = 0.0
        self.drag_samples: list[tuple[float, float, float]] = []
        self.drag_speed = 0.0
        self.drag_vx = 0.0
        self.dangle = 0.0
        self.flip_active = False
        self.flip: dict | None = None
        self.flip_progress = 0.0
        self.flip_angle = 0.0

        # Частицы
        self.hearts: list[dict] = []
        self.puffs: list[dict] = []
        self.heart_accum = 0.0

        # Танец под музыку: состояние приходит из beat.MusicListener
        self.beat_state = None
        self.dance_enabled = True
        self.dance = 0.0
        self.dance_pulse = 0.0
        self.dance_phase = 0.0
        self._seen_beat_id = 0
        self.notes: list[dict] = []
        self._last_note_at = -10.0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ------------------------------------------------------------------ API
    def set_palette(self, palette_id: str) -> None:
        if palette_id not in PALETTES:
            palette_id = "ginger"
        self.palette_id = palette_id
        self.pal = PALETTES[palette_id]
        self.update()

    def set_beat_state(self, state) -> None:
        self.beat_state = state

    def set_dance_enabled(self, enabled: bool) -> None:
        self.dance_enabled = bool(enabled)
        if not self.dance_enabled:
            self.dance = 0.0
            self.dance_pulse = 0.0
            self.notes.clear()

    def relocate_default(self, x: int, y: int) -> None:
        self._reset_motion_state()
        self.move(int(x), int(y))
        self.position_settled.emit()

    def _reset_motion_state(self) -> None:
        if self.petting:
            self.sound.stop_purr()
        self.petting = False
        self.pressed = False
        self.pet_activated = False
        self.dragging = False
        self.drag_samples = []
        self.drag_speed = 0.0
        self.drag_vx = 0.0
        self.jump_active = False
        self.jump = None
        self.jump_progress = 0.0
        self.flip_active = False
        self.flip = None
        self.flip_progress = 0.0
        self.flip_angle = 0.0
        self.dangle = 0.0
        self.landed_at = -10.0
        self.setCursor(Qt.PointingHandCursor)

    # --------------------------------------------------------------- helpers
    def _is_over_cat(self, pos: QPointF) -> bool:
        x, y = pos.x(), pos.y()
        if ((x - 130) / 75.0) ** 2 + ((y - 110) / 64.0) ** 2 <= 1.0:
            return True
        if ((x - 130) / 69.0) ** 2 + ((y - 185) / 59.0) ** 2 <= 1.0:
            return True
        if 160 <= x <= 240 and 122 <= y <= 234:  # хвост
            return True
        if 88 <= x <= 172 and 214 <= y <= 242:  # лапки
            return True
        return False

    def _avail_geometry(self, global_pos: QPointF | None = None) -> QRect:
        screen = None
        if global_pos is not None:
            screen = QApplication.screenAt(global_pos.toPoint())
        if screen is None:
            screen = QApplication.screenAt(self.frameGeometry().center())
        if screen is None:
            screen = QApplication.primaryScreen()
        if screen is None:
            screen = self.screen()
        return screen.availableGeometry()

    def _spawn_heart(self, x: float | None = None, y: float | None = None) -> None:
        if x is None or y is None:
            if self.petting and self.last_pet_pos is not None:
                x = max(70.0, min(190.0, self.last_pet_pos.x() + random.uniform(-22, 22)))
                y = max(50.0, min(190.0, self.last_pet_pos.y() - random.uniform(12, 34)))
            else:
                x = random.uniform(82, 178)
                y = random.uniform(80, 150)
        self.hearts.append(
            {
                "x": x,
                "y": y,
                "vx": random.uniform(-10, 10),
                "vy": random.uniform(-46, -28),
                "size": random.uniform(7.5, 13.0),
                "phase": random.uniform(0, math.tau),
                "age": 0.0,
                "life": random.uniform(0.85, 1.35),
                "color": random.choice(["#FF6F91", "#FF8FA8", "#FF5577", "#F472B6"]),
            }
        )

    def _spawn_landing_puffs(self) -> None:
        for side in (-1, 1):
            for _ in range(3):
                self.puffs.append(
                    {
                        "x": 130 + side * random.uniform(42, 66),
                        "y": 236 - random.uniform(0, 8),
                        "vx": side * random.uniform(28, 58),
                        "vy": -random.uniform(6, 22),
                        "r": random.uniform(3.5, 7.5),
                        "age": 0.0,
                        "life": random.uniform(0.26, 0.42),
                    }
                )

    def _spawn_sparkles(self, count: int, x: float | None = None, y: float | None = None,
                        spread: float = 44.0) -> None:
        for _ in range(count):
            if len(self.sparkles) >= 28:
                break
            sx = (130.0 + random.uniform(-spread, spread)) if x is None else (x + random.uniform(-spread, spread) * 0.5)
            sy = (random.uniform(86.0, 190.0)) if y is None else (y + random.uniform(-spread, spread) * 0.5)
            self.sparkles.append(
                {
                    "x": sx,
                    "y": sy,
                    "vx": random.uniform(-16.0, 16.0),
                    "vy": random.uniform(-34.0, -10.0),
                    "size": random.uniform(3.2, 6.8),
                    "phase": random.uniform(0.0, math.tau),
                    "age": 0.0,
                    "life": random.uniform(0.55, 1.05),
                    "color": random.choice(["#FFE7A8", "#FFD1E0", "#FFF4C2", "#E9D5FF", "#FFFFFF"]),
                }
            )

    def _spawn_note(self) -> None:
        side = random.choice((-1, 1))
        self.notes.append(
            {
                "x": 130.0 + side * random.uniform(34.0, 62.0),
                "y": random.uniform(84.0, 128.0),
                "vx": side * random.uniform(4.0, 12.0),
                "vy": -random.uniform(24.0, 36.0),
                "size": random.uniform(17.0, 25.0),
                "kind": random.choice((1, 1, 2)),
                "phase": random.uniform(0.0, math.tau),
                "age": 0.0,
                "life": random.uniform(1.1, 1.65),
                "color": random.choice(["#FF6F91", "#FF8FA8", "#C084FC", "#F472B6"]),
            }
        )

    def _update_particles(self, dt: float) -> None:
        for n in self.notes:
            n["age"] += dt
            n["x"] += (n["vx"] + math.sin(n["age"] * 3.2 + n["phase"]) * 9.0) * dt
            n["y"] += n["vy"] * dt
        self.notes = [n for n in self.notes if n["age"] < n["life"]]

        for h in self.hearts:
            h["age"] += dt
            h["x"] += (h["vx"] + math.sin(h["age"] * 5.0 + h["phase"]) * 15.0) * dt
            h["y"] += h["vy"] * dt
            h["vy"] *= (1.0 - 0.35 * dt)
        self.hearts = [h for h in self.hearts if h["age"] < h["life"]]

        for f in self.puffs:
            f["age"] += dt
            f["x"] += f["vx"] * dt
            f["y"] += f["vy"] * dt
            f["vx"] *= (1.0 - 2.2 * dt)
            f["vy"] *= (1.0 - 1.2 * dt)
            f["r"] += 10.0 * dt
        self.puffs = [f for f in self.puffs if f["age"] < f["life"]]

        for sp in self.sparkles:
            sp["age"] += dt
            sp["x"] += (sp["vx"] + math.sin(sp["age"] * 6.0 + sp["phase"]) * 10.0) * dt
            sp["y"] += sp["vy"] * dt
            sp["vy"] *= (1.0 - 1.1 * dt)
        self.sparkles = [sp for sp in self.sparkles if sp["age"] < sp["life"]]

    # ------------------------------------------------------------- animation
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = now - self.last_tick
        if dt > 0.08:
            dt = 0.08
        if dt < 0.0:
            dt = 0.0
        self.last_tick = now
        self.t += dt

        # Если кнопку отпустили вне окна и release не пришёл
        if self.pressed and not (QApplication.mouseButtons() & Qt.LeftButton):
            self._finish_press(cancelled=True)

        # Прыжок от клика
        if self.jump_active and self.jump is not None:
            j = self.jump
            j["t"] += dt / j["dur"]
            p = min(1.0, j["t"])
            self.jump_progress = p
            x = j["sx"] + (j["tx"] - j["sx"]) * p
            y = j["sy"] - j["height"] * 4.0 * p * (1.0 - p)
            self.move(int(round(x)), int(round(y)))
            if j["t"] >= 1.0:
                self.move(int(j["tx"]), int(j["ty"]))
                self.jump_active = False
                self.jump = None
                self.jump_progress = 0.0
                self.landed_at = self.t
                self._spawn_landing_puffs()
                self._spawn_sparkles(5, y=212.0, spread=52.0)
                self.position_settled.emit()

        # Сальто и падение вниз после переноски
        if self.flip_active and self.flip is not None:
            f = self.flip
            f["t"] += dt / f["dur"]
            p = min(1.0, f["t"])
            self.flip_progress = p
            self.flip_angle = f["spin"] * p
            x = f["sx"] + (f["tx"] - f["sx"]) * p
            # Ускорение свободного падения: сначала медленно, к земле быстрее
            y = f["sy"] + (f["ty"] - f["sy"]) * (p ** 1.65)
            self.move(int(round(x)), int(round(y)))
            if f["t"] >= 1.0:
                self.move(int(round(f["tx"])), int(round(f["ty"])))
                self.flip_active = False
                self.flip = None
                self.flip_progress = 0.0
                self.flip_angle = 0.0
                self.landed_at = self.t
                self._spawn_landing_puffs()
                self._spawn_sparkles(6, y=212.0, spread=54.0)
                self.position_settled.emit()

        # Плавное появление/исчезновение «висячих» лапок
        target_dangle = 1.0 if self.dragging else 0.0
        self.dangle += (target_dangle - self.dangle) * min(1.0, dt * 14.0)
        if not self.dragging and self.dangle < 0.01:
            self.dangle = 0.0

        # Танец под музыку: читаем снимок детектора бита
        busy = self.jump_active or self.flip_active or self.dragging
        music_active = False
        bpm = 0.0
        if self.dance_enabled and self.beat_state is not None:
            beat_id, last_beat, bpm, strength, _level = self.beat_state.snapshot()
            now_perf = time.perf_counter()
            if beat_id != self._seen_beat_id and beat_id > 0:
                self._seen_beat_id = beat_id
                if now_perf - last_beat < 0.6:
                    self.dance_pulse = max(self.dance_pulse, 0.55 + 0.45 * max(0.0, min(1.0, strength)))
                    if (
                        now_perf - self._last_note_at >= 0.22
                        and len(self.notes) < 10
                        and random.random() < 0.8
                    ):
                        self._last_note_at = now_perf
                        self._spawn_note()
                    if random.random() < 0.55:
                        self._spawn_sparkles(1, spread=66.0)
            music_active = (now_perf - last_beat) < 1.15
        target_dance = 1.0 if (self.dance_enabled and music_active and not busy) else 0.0
        if self.dance_enabled:
            rate_d = 5.0 if target_dance > self.dance else 2.2
            self.dance += (target_dance - self.dance) * min(1.0, dt * rate_d)
            if self.dance < 0.005:
                self.dance = 0.0
            self.dance_pulse *= math.exp(-dt * 5.2)
            dance_hz = (bpm / 60.0) if 55.0 <= bpm <= 190.0 else 1.9
            self.dance_phase += dt * dance_hz
        else:
            self.dance = 0.0
            self.dance_pulse = 0.0

        # Настроение
        target_happy = 1.0 if (self.petting or self.t < self.happy_until or self.dance > 0.6) else 0.0
        rate = 10.0 if target_happy > self.happy else 4.2
        self.happy += (target_happy - self.happy) * min(1.0, dt * rate)

        target_startle = 1.0 if (self.jump_active or self.flip_active or self.dragging) else 0.0
        self.startle += (target_startle - self.startle) * min(1.0, dt * 14.0)

        # Хвост
        if self.jump_active or self.flip_active:
            target_tail = -26.0 + math.sin(self.t * 22.0) * 5.0
        elif self.dragging:
            target_tail = math.sin(self.t * 3.4) * 4.0
        elif self.dance > 0.25 and not self.petting:
            target_tail = (
                math.sin(self.dance_phase * math.tau) * 17.0 * self.dance
                + math.sin(self.t * 3.0) * 4.0
            )
        elif self.happy > 0.35:
            target_tail = math.sin(self.t * 9.5) * 15.0 - 4.0
        else:
            target_tail = math.sin(self.t * 2.1) * 6.0
        self.tail_angle += (target_tail - self.tail_angle) * min(1.0, dt * 12.0)

        # Сердечки при глажке
        if self.petting:
            self.heart_accum += dt
            interval = random.uniform(0.24, 0.32)
            if self.heart_accum >= interval:
                self.heart_accum = 0.0
                self._spawn_heart()

        self._update_particles(dt)

        # Моргание (иногда двойное) и независимые подёргивания ушей
        if self.t >= self.next_blink:
            self.blink_start = self.t
            self.next_blink = self.t + random.uniform(2.0, 5.5)
            if random.random() < 0.28:
                self.blink_queue = 1
        if self.blink_queue > 0 and self.t >= self.blink_start + 0.40:
            self.blink_queue = 0
        if self.t >= self.next_twitch_l:
            self.twitch_l_start = self.t
            self.next_twitch_l = self.t + random.uniform(1.8, 5.8)
        if self.t >= self.next_twitch_r:
            self.twitch_r_start = self.t
            self.next_twitch_r = self.t + random.uniform(1.8, 5.8)

        # Лёгкий наклон головы к курсору — котик как будто следит за ним
        if not busy:
            cursor_local = self.mapFromGlobal(QCursor.pos())
            target_head_tilt = max(-7.5, min(7.5, (cursor_local.x() - 130.0) / 15.0))
            self.head_tilt += (target_head_tilt - self.head_tilt) * min(1.0, dt * 6.0)
        else:
            self.head_tilt += (0.0 - self.head_tilt) * min(1.0, dt * 10.0)

        # Мурчание: мягко нарастает при глажке и тает после неё
        target_purr = 1.0 if self.petting else 0.0
        self.purr += (target_purr - self.purr) * min(1.0, dt * (6.0 if self.petting else 2.6))
        if self.purr < 0.005 and not self.petting:
            self.purr = 0.0

        # Редкие искорки-звёздочки, когда котику хорошо
        if self.t >= self.next_idle_sparkle:
            self.next_idle_sparkle = self.t + random.uniform(2.2, 4.8)
            if self.happy > 0.5 or self.dance > 0.4 or self.petting:
                self._spawn_sparkles(random.randint(1, 2), spread=60.0)

        self.update()

    # ----------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        t = self.t
        busy = self.jump_active or self.flip_active or self.dragging
        blink = 1.0
        if not busy and self.happy < 0.45:
            for offset in ((0.0, 0.26) if self.blink_queue > 0 else (0.0,)):
                bp = (t - self.blink_start - offset) / 0.14
                if 0.0 <= bp <= 1.0:
                    blink = min(blink, max(0.0, 1.0 - math.sin(math.pi * bp)))

        ear_twitch_l = 0.0
        tp = (t - self.twitch_l_start) / 0.24
        if 0.0 <= tp <= 1.0:
            ear_twitch_l = 10.0 * math.sin(tp * math.pi) * math.sin(tp * math.pi * 3.0)
        ear_twitch_r = 0.0
        tp = (t - self.twitch_r_start) / 0.24
        if 0.0 <= tp <= 1.0:
            ear_twitch_r = 10.0 * math.sin(tp * math.pi) * math.sin(tp * math.pi * 3.0)

        breath = math.sin(t * 2.2)
        squash_x = 1.0 + 0.004 * breath
        squash_y = 1.0 + 0.014 * breath
        head_bob = 1.4 * math.sin(t * 2.2 - 0.5)
        tilt = math.sin(t * 1.25) * 0.9 * (1.0 - 0.5 * min(1.0, self.happy))
        air = 0.0
        purr_now = min(1.0, self.purr)
        paw_knead = purr_now if self.petting else 0.0
        whisker_sway = 1.2 * math.sin(t * 1.9) + (0.0 if busy else 0.0)

        # Котик висит на руках: вытягивается и тихонько покачивается
        if self.dangle > 0.01:
            d = self.dangle
            squash_y *= 1.0 + 0.045 * d
            squash_x *= 1.0 - 0.025 * d
            tilt += math.sin(t * 4.2) * 2.4 * d
            head_bob *= (1.0 - 0.6 * d)

        if self.jump_active and self.jump is not None:
            p_j = self.jump_progress
            air = math.sin(math.pi * p_j)
            tilt = self.jump["dir"] * 15.0 * math.sin(math.pi * p_j)
            squash_x = 1.0 + 0.06 * air
            squash_y = 1.0 - 0.045 * air
            head_bob *= (1.0 - air)
        elif self.flip_active and self.flip is not None:
            air = 1.0
            squash_x = 1.03
            squash_y = 0.985
            head_bob = 0.0
        else:
            dl = t - self.landed_at
            if 0.0 <= dl < 0.7:
                s = math.exp(-dl * 11.0) * math.cos(dl * 26.0)
                squash_x *= 1.0 + 0.11 * s
                squash_y *= 1.0 - 0.15 * s

        # Танец под музыку: покачивание в такт + подскок на удар + сжатие/растяжение
        dance_offset = 0.0
        if self.dance > 0.01 and not busy:
            d = self.dance
            beat = min(1.2, self.dance_pulse)
            swing = math.sin(self.dance_phase * math.tau)
            tilt += swing * 7.5 * d
            dance_offset = (2.0 + 9.5 * beat) * d
            squash_x *= 1.0 + 0.045 * beat * d
            squash_y *= 1.0 - 0.06 * beat * d
            head_bob = (
                head_bob * (1.0 - 0.5 * d)
                + math.sin(self.dance_phase * math.tau * 2.0 + 0.7) * 3.4 * d
                + beat * 2.2 * d
            )

        # Зрачки следят за курсором; на весу — испуганно бегают
        if self.dragging or self.dangle > 0.35:
            pupil_dx = math.sin(t * 21.0) * 1.8
            pupil_dy = math.sin(t * 15.7 + 0.8) * 1.4
        else:
            cursor_local = self.mapFromGlobal(QCursor.pos())
            ndx = max(-1.0, min(1.0, (cursor_local.x() - 130) / 85.0))
            ndy = max(-1.0, min(1.0, (cursor_local.y() - 112) / 85.0))
            pupil_dx = ndx * 3.2
            pupil_dy = ndy * 2.4

        p.save()
        if self.flip_active:
            # Сальто: вращаем всего котика вокруг центра
            p.translate(130.0, 150.0)
            p.rotate(self.flip_angle)
            p.translate(-130.0, -150.0)
        if dance_offset > 0.0:
            p.translate(0.0, -dance_offset)

        draw_cat(
            p,
            self.pal,
            time=t,
            blink=blink,
            happy=self.happy,
            startle=self.startle,
            tail_angle=self.tail_angle,
            ear_twitch=0.0,
            ear_twitch_left=ear_twitch_l,
            ear_twitch_right=-ear_twitch_r,
            pupil_dx=pupil_dx,
            pupil_dy=pupil_dy,
            squash_x=squash_x,
            squash_y=squash_y,
            tilt=tilt,
            air=air,
            head_bob=head_bob,
            dangle=self.dangle,
            draw_shadow=not (self.dragging or self.flip_active or self.dangle > 0.05),
            head_tilt=self.head_tilt,
            whisker_sway=whisker_sway,
            paw_knead=paw_knead,
            purr=purr_now,
        )
        p.restore()

        # Капелька пота у испуганного котика на весу
        if self.dangle > 0.15:
            da = max(0.0, min(1.0, self.dangle))
            dx = 202.0 + 2.5 * math.sin(t * 4.0)
            dy = 84.0 + 3.5 * math.sin(t * 5.3 + 0.5)
            drop = QPainterPath()
            drop.moveTo(dx, dy - 8.0)
            drop.quadTo(dx + 6.0, dy + 2.0, dx, dy + 6.0)
            drop.quadTo(dx - 6.0, dy + 2.0, dx, dy - 8.0)
            p.setPen(QPen(QColor(120, 180, 230, int(210 * da)), 1.6))
            p.setBrush(QColor(175, 220, 250, int(200 * da)))
            p.drawPath(drop)

        # Пыль при приземлении
        for f in self.puffs:
            k = f["age"] / f["life"]
            alpha = int(150 * (1.0 - k) ** 1.4)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(250, 247, 250, alpha))
            p.drawEllipse(QPointF(f["x"], f["y"]), f["r"], f["r"] * 0.8)

        # Сердечки
        for h in self.hearts:
            k = h["age"] / h["life"]
            alpha = int(255 * min(1.0, h["age"] / 0.10) * (1.0 - k) ** 0.8)
            if alpha <= 0:
                continue
            pop = 0.65 + 0.35 * min(1.0, h["age"] / 0.16)
            rot = math.sin(h["age"] * 4.5 + h["phase"]) * 14.0
            self._draw_heart(p, h["x"], h["y"], h["size"] * pop, rot, QColor(h["color"]), alpha)

        # Искринки-звёздочки: мягкое сияние при радости, танце и приземлении
        for sp in self.sparkles:
            k = sp["age"] / sp["life"]
            fade = min(1.0, sp["age"] / 0.10) * (1.0 - k) ** 1.2
            if fade <= 0.0:
                continue
            twinkle = 0.55 + 0.45 * math.sin(sp["age"] * 9.0 + sp["phase"])
            size = sp["size"] * (0.55 + 0.45 * twinkle)
            alpha = int(235 * fade * (0.55 + 0.45 * twinkle))
            col = QColor(sp["color"])
            col.setAlpha(alpha)
            glow = QColor(sp["color"])
            glow.setAlpha(int(alpha * 0.28))
            cx0, cy0 = sp["x"], sp["y"]
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx0, cy0), size * 1.7, size * 1.7)
            p.setBrush(col)
            star = QPainterPath()
            star.moveTo(cx0, cy0 - size)
            star.quadTo(cx0 + size * 0.18, cy0 - size * 0.18, cx0 + size, cy0)
            star.quadTo(cx0 + size * 0.18, cy0 + size * 0.18, cx0, cy0 + size)
            star.quadTo(cx0 - size * 0.18, cy0 + size * 0.18, cx0 - size, cy0)
            star.quadTo(cx0 - size * 0.18, cy0 - size * 0.18, cx0, cy0 - size)
            p.drawPath(star)

        # Нотки, летящие вверх в такт музыке (векторные, без шрифтов)
        for n in self.notes:
            k = n["age"] / n["life"]
            fade = min(1.0, n["age"] / 0.12) * (1.0 - k) ** 0.9
            if fade <= 0.0:
                continue
            pop = 0.7 + 0.3 * min(1.0, n["age"] / 0.14)
            rot = math.sin(n["age"] * 3.8 + n["phase"]) * 16.0
            self._draw_note(
                p, n["x"], n["y"], n["size"] * pop, rot, QColor(n["color"]),
                int(255 * fade), n["kind"],
            )

        # Восклицательный знак при испуге (прыжок, переноска, сальто)
        bang_alpha = 0.0
        bang_x, bang_y = 202.0, 66.0
        bang_pop = 1.0
        bang_rot = 13.0
        if self.jump_active and self.jump is not None:
            p_j = self.jump_progress
            if p_j < 0.85:
                bang_alpha = 255.0 if p_j < 0.55 else 255.0 * (1.0 - (p_j - 0.55) / 0.30)
                bang_pop = 0.55 + 0.45 * min(1.0, p_j / 0.12)
                bang_y = 66.0 - 10.0 * min(1.0, p_j * 5.0)
        elif self.dragging:
            bang_alpha = 255.0
            bang_pop = 0.94 + 0.08 * math.sin(t * 26.0)
            bang_x += math.sin(t * 41.0) * 2.2
            bang_rot = 13.0 + math.sin(t * 37.0) * 6.0
        elif self.flip_active and self.flip is not None and self.flip_progress < 0.55:
            fp = self.flip_progress
            bang_alpha = 255.0 if fp < 0.30 else 255.0 * (1.0 - (fp - 0.30) / 0.25)

        if bang_alpha > 0.0:
            alpha = int(max(0, min(255, bang_alpha)))
            p.save()
            p.translate(bang_x, bang_y)
            p.rotate(bang_rot)
            p.scale(bang_pop, bang_pop)
            outline = QColor(self.pal["outline"])
            outline.setAlpha(alpha)
            p.setPen(QPen(outline, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(QColor(255, 92, 102, alpha))
            bar = QPainterPath()
            bar.addRoundedRect(QRectF(-5.0, -34.0, 10.0, 27.0), 5.0, 5.0)
            p.drawPath(bar)
            p.drawEllipse(QPointF(0.0, 4.0), 5.6, 5.6)
            p.restore()

        p.end()

    @staticmethod
    def _draw_note(p: QPainter, x: float, y: float, s: float, rot_deg: float,
                   color: QColor, alpha: int, kind: int) -> None:
        """Векторная нотка: kind=1 — одна восьмая, kind=2 — две связанные."""
        col = QColor(color)
        col.setAlpha(alpha)
        p.save()
        p.translate(x, y)
        p.rotate(rot_deg)
        p.setPen(Qt.NoPen)
        p.setBrush(col)

        def head(cx: float, cy: float) -> None:
            p.save()
            p.translate(cx, cy)
            p.rotate(-22.0)
            p.drawEllipse(QPointF(0.0, 0.0), s * 0.30, s * 0.21)
            p.restore()

        if kind == 2:
            r = s * 0.085
            head(-s * 0.32, s * 0.34)
            head(s * 0.38, s * 0.20)
            p.setPen(QPen(col, r * 2.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(-s * 0.04, s * 0.26), QPointF(-s * 0.04, -s * 0.46))
            p.drawLine(QPointF(s * 0.66, s * 0.12), QPointF(s * 0.66, -s * 0.60))
            p.setPen(Qt.NoPen)
            beam = QPainterPath()
            beam.moveTo(-s * 0.10, -s * 0.44)
            beam.lineTo(s * 0.72, -s * 0.62)
            beam.lineTo(s * 0.72, -s * 0.44)
            beam.lineTo(-s * 0.10, -s * 0.26)
            beam.closeSubpath()
            p.drawPath(beam)
        else:
            head(-s * 0.10, s * 0.38)
            p.setPen(QPen(col, s * 0.17, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(s * 0.14, s * 0.32), QPointF(s * 0.14, -s * 0.56))
            p.setPen(Qt.NoPen)
            flag = QPainterPath()
            flag.moveTo(s * 0.14, -s * 0.56)
            flag.cubicTo(s * 0.28, -s * 0.42, s * 0.58, -s * 0.34, s * 0.50, -s * 0.02)
            flag.cubicTo(s * 0.52, -s * 0.26, s * 0.34, -s * 0.30, s * 0.14, -s * 0.34)
            flag.closeSubpath()
            p.drawPath(flag)
        p.restore()

    @staticmethod
    def _draw_heart(p: QPainter, x: float, y: float, s: float, rot_deg: float, color: QColor, alpha: int) -> None:
        p.save()
        p.translate(x, y)
        p.rotate(rot_deg)
        path = QPainterPath()
        path.moveTo(0, s * 0.9)
        path.cubicTo(-s * 1.4, s * 0.0, -s * 0.85, -s * 1.15, 0, -s * 0.35)
        path.cubicTo(s * 0.85, -s * 1.15, s * 1.4, s * 0.0, 0, s * 0.9)
        col = QColor(color)
        col.setAlpha(alpha)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPath(path)
        p.setBrush(QColor(255, 255, 255, int(alpha * 0.55)))
        p.drawEllipse(QPointF(-s * 0.42, -s * 0.50), s * 0.22, s * 0.14)
        p.restore()

    # ---------------------------------------------------------------- mouse
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            if self.jump_active or self.flip_active:
                event.accept()
                return
            pos = QPointF(event.position())
            self.pressed = True
            self.press_on_cat = self._is_over_cat(pos)
            self.press_pos = QPointF(pos)
            self.last_pos = QPointF(pos)
            self.last_pet_pos = QPointF(pos)
            self.press_time = time.perf_counter()
            self.moved_dist = 0.0
            self.pet_activated = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self.pressed:
            if self.dragging:
                self._update_drag(event.globalPosition())
                event.accept()
                return

            pos = event.position()
            gpos = event.globalPosition()
            dx = pos.x() - self.last_pos.x()
            dy = pos.y() - self.last_pos.y()
            self.moved_dist += math.hypot(dx, dy)
            self.last_pos = QPointF(pos)
            self.last_pet_pos = QPointF(pos)

            # Потянули вверх — берём котика на руки вместо глажки
            if not self.pet_activated:
                up = self.press_pos.y() - pos.y()
                if self.press_on_cat and up >= PICKUP_UP and self.moved_dist >= PICKUP_UP:
                    self._start_drag(gpos)
                    event.accept()
                    return

            over = self._is_over_cat(pos)
            if not self.pet_activated and self.moved_dist >= 8.0 and self.press_on_cat and over:
                self.pet_activated = True
                self.petting = True
                self.happy_until = 0.0
                self.heart_accum = 0.0
                self.sound.start_purr()
                self._spawn_heart()
                self._spawn_heart()
                self._spawn_heart()
            elif self.pet_activated:
                if over:
                    if not self.petting:
                        self.petting = True
                        self.sound.start_purr()
                        self._spawn_heart()
                else:
                    if self.petting:
                        self.petting = False
                        self.sound.stop_purr()
                        self.happy_until = self.t + 0.45
                    # Ушли далеко от места нажатия — значит, котика утаскивают
                    dist_from_press = math.hypot(
                        pos.x() - self.press_pos.x(), pos.y() - self.press_pos.y()
                    )
                    if self.press_on_cat and dist_from_press >= 26.0:
                        self._start_drag(gpos)
            elif self.press_on_cat and not over and self.moved_dist >= 22.0:
                self._start_drag(gpos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            if self.pressed:
                self.last_pos = QPointF(event.position())
                if self.dragging:
                    self._end_drag()
                else:
                    self._finish_press(cancelled=False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _finish_press(self, cancelled: bool) -> None:
        if self.dragging:
            # Кнопку отпустили (или захват мыши сорвался) — опускаем котика
            self._end_drag()
            return
        if not self.pressed:
            return
        was_pressed = self.pressed
        was_pet = self.pet_activated
        moved = self.moved_dist
        elapsed = time.perf_counter() - self.press_time
        click_pos = QPointF(self.press_pos)

        self.pressed = False
        if self.petting:
            self.petting = False
            self.sound.stop_purr()
            self.happy_until = self.t + 0.55
        self.pet_activated = False

        if (
            was_pressed
            and not cancelled
            and not was_pet
            and self.press_on_cat
            and moved < 8.0
            and elapsed < 0.5
            and not self.jump_active
            and not self.flip_active
        ):
            self._start_jump(click_pos)

    # ---------------------------------------------------- переноска и сальто
    def _start_drag(self, gpos: QPointF) -> None:
        if self.dragging or self.jump_active or self.flip_active:
            return
        if self.petting:
            self.petting = False
            self.sound.stop_purr()
        self.happy_until = 0.0
        # pet_activated=True подавляет клик-прыжок при отпускании
        self.pet_activated = True
        self.dragging = True
        now = time.perf_counter()
        self.drag_started_at = now
        self.drag_grab = QPointF(gpos.x() - self.x(), gpos.y() - self.y())
        self.drag_samples = [(now, gpos.x(), gpos.y())]
        self.drag_speed = 0.0
        self.drag_vx = 0.0
        self.setCursor(Qt.ClosedHandCursor)
        self.sound.play_mrrp()

    def _update_drag(self, gpos: QPointF) -> None:
        if not self.dragging:
            return
        now = time.perf_counter()
        # Пауза между движениями — старая история скорости больше не актуальна
        if self.drag_samples and now - self.drag_samples[-1][0] > 0.06:
            self.drag_samples = []
        self.drag_samples.append((now, gpos.x(), gpos.y()))
        # Окно 60 мс: по нему считаем скорость и ловим резкий рывок
        while len(self.drag_samples) > 2 and now - self.drag_samples[0][0] > 0.06:
            self.drag_samples.pop(0)

        win_speed = 0.0
        if len(self.drag_samples) >= 2:
            t0, x0, y0 = self.drag_samples[0]
            dt = now - t0
            if dt > 0.004:
                self.drag_vx = (gpos.x() - x0) / dt
                win_speed = math.hypot(gpos.x() - x0, gpos.y() - y0) / dt
        # Мгновенная скорость между соседними событиями ловит короткий резкий рывок
        inst_speed = 0.0
        if len(self.drag_samples) >= 2:
            t1, x1, y1 = self.drag_samples[-2]
            dt1 = now - t1
            if dt1 > 0.001:
                inst_speed = math.hypot(gpos.x() - x1, gpos.y() - y1) / dt1
        self.drag_speed = max(win_speed, inst_speed)

        avail = self._avail_geometry(gpos)
        nx = gpos.x() - self.drag_grab.x()
        ny = gpos.y() - self.drag_grab.y()
        nx = max(float(avail.left()), min(float(avail.right() - self.width() + 1), nx))
        ny = max(float(avail.top()), min(float(avail.bottom() - self.height() + 1), ny))
        self.move(int(round(nx)), int(round(ny)))

        # Резкий рывок мышью — котик выскальзывает и падает с сальто
        if now - self.drag_started_at >= 0.08 and self.drag_speed >= SLIP_SPEED:
            self._slip_from_drag()

    def _slip_from_drag(self) -> None:
        if not self.dragging:
            return
        self.dragging = False
        self.pressed = False
        self.pet_activated = False
        self.setCursor(Qt.PointingHandCursor)
        drift = max(-120.0, min(120.0, self.drag_vx * 0.10))
        self._start_fall(spin=True, noisy=True, drift=drift)

    def _end_drag(self) -> None:
        if not self.dragging:
            self.pressed = False
            self.pet_activated = False
            return
        self.dragging = False
        self.pressed = False
        self.pet_activated = False
        self.setCursor(Qt.PointingHandCursor)

        avail = self._avail_geometry(None)
        floor_y = float(avail.bottom() - self.height() + 1)
        height = floor_y - float(self.y())
        if height >= FLIP_MIN_HEIGHT:
            drift = max(-110.0, min(110.0, self.drag_vx * 0.08))
            self._start_fall(spin=True, noisy=True, drift=drift)
        else:
            self._start_fall(spin=False, noisy=False, drift=0.0)

    def _start_fall(self, *, spin: bool, noisy: bool, drift: float = 0.0) -> None:
        if self.jump_active or self.flip_active:
            return
        if self.petting:
            self.petting = False
            self.sound.stop_purr()
        self.happy_until = 0.0

        avail = self._avail_geometry(None)
        sx = float(self.x())
        sy = float(self.y())

        def clamp_x(v: float) -> float:
            return max(float(avail.left()), min(float(avail.right() - self.width() + 1), v))

        tx = clamp_x(sx + drift)
        ty = float(avail.bottom() - self.height() + 1)
        height = max(0.0, ty - sy)

        if height < 0.5:
            self.move(int(round(tx)), int(round(ty)))
            self.landed_at = self.t
            self._spawn_landing_puffs()
            self.position_settled.emit()
            return

        if noisy:
            self.sound.play_meow()

        dur = max(0.28, min(0.95, 0.26 + height / 1500.0))
        direction = -1.0 if drift >= 0.0 else 1.0
        if abs(drift) < 1e-6:
            direction = -1.0 if self.drag_vx >= 0.0 else 1.0

        self.hearts.clear()
        self.heart_accum = 0.0
        self.flip = {
            "sx": sx,
            "sy": sy,
            "tx": tx,
            "ty": ty,
            "t": 0.0,
            "dur": dur,
            "spin": direction * 360.0 if spin else 0.0,
        }
        self.flip_active = True
        self.flip_progress = 0.0
        self.flip_angle = 0.0
        self.landed_at = -10.0
        self.startle = max(self.startle, 0.6)

    def _start_jump(self, click_local: QPointF) -> None:
        if self.jump_active or self.flip_active:
            return
        self.petting = False
        self.sound.stop_purr()
        self.happy_until = 0.0
        self.sound.play_meow()

        cx = 130.0
        dx = cx - click_local.x()
        prefer_dir = 1 if dx >= 0 else -1
        if abs(dx) < 8.0:
            prefer_dir = random.choice((-1, 1))

        avail = self._avail_geometry(None)

        sx = float(self.x())
        sy = float(self.y())

        def clamp_x(v: float) -> float:
            return max(float(avail.left()), min(float(avail.right() - self.width() + 1), v))

        dist = random.uniform(105.0, 165.0)
        tx = clamp_x(sx + prefer_dir * dist)
        if abs(tx - sx) < 40.0:
            alt = clamp_x(sx - prefer_dir * dist)
            if abs(alt - sx) > abs(tx - sx):
                tx = alt

        ty = max(float(avail.top()), min(float(avail.bottom() - self.height() + 1), sy))

        if abs(tx - sx) < 1.0:
            direction = prefer_dir
        else:
            direction = 1 if tx > sx else -1

        self.hearts.clear()
        self.heart_accum = 0.0
        self.jump = {
            "sx": sx,
            "sy": sy,
            "tx": tx,
            "ty": ty,
            "t": 0.0,
            "dur": random.uniform(0.58, 0.70),
            "height": random.uniform(72.0, 96.0),
            "dir": direction,
        }
        self.jump_active = True
        self.jump_progress = 0.0
        self.landed_at = -10.0
        self.startle = max(self.startle, 0.55)

    # ----------------------------------------------------------- context menu
    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        menu.setStyleSheet(MENU_STYLE)

        act_settings = menu.addAction("Настройки…")
        act_settings.triggered.connect(self.settings_requested.emit)

        act_sound = menu.addAction("Звук")
        act_sound.setCheckable(True)
        act_sound.setChecked(self.sound.enabled)
        act_sound.triggered.connect(self.sound_set_requested.emit)

        act_dance = menu.addAction("Танец под музыку")
        act_dance.setCheckable(True)
        act_dance.setChecked(self.dance_enabled)
        act_dance.triggered.connect(self.dance_set_requested.emit)

        menu.addSeparator()
        act_reset = menu.addAction("Вернуть кота на место")
        act_reset.triggered.connect(self.reset_position_requested.emit)

        menu.addSeparator()
        act_quit = menu.addAction("Выход")
        act_quit.triggered.connect(self.quit_requested.emit)

        menu.exec(event.globalPos())
        event.accept()
