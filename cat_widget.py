"""Виджет котика: прозраное окно поверх рабочего стола, анимация, глажка и прыжки."""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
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
        self.setToolTip("Зажмите и двигайте мышью — погладить. Клик — котик отпрыгнет.")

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

        # Сон/моргание/уши
        self.next_blink = 1.8
        self.blink_start = -10.0
        self.next_twitch = 3.0
        self.twitch_start = -10.0

        # Нажатие/глажка/клик
        self.pressed = False
        self.press_on_cat = False
        self.press_pos = QPointF()
        self.last_pos = QPointF()
        self.press_time = 0.0
        self.moved_dist = 0.0
        self.pet_activated = False

        # Прыжок
        self.jump_active = False
        self.jump: dict | None = None
        self.jump_progress = 0.0
        self.landed_at = -10.0

        # Частицы
        self.hearts: list[dict] = []
        self.puffs: list[dict] = []
        self.heart_accum = 0.0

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

    def relocate_default(self, x: int, y: int) -> None:
        self.jump_active = False
        self.jump = None
        self.jump_progress = 0.0
        self.landed_at = -10.0
        self.move(int(x), int(y))
        self.position_settled.emit()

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

    def _update_particles(self, dt: float) -> None:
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

        # Прыжок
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
                self.position_settled.emit()

        # Настроение
        target_happy = 1.0 if (self.petting or self.t < self.happy_until) else 0.0
        rate = 10.0 if target_happy > self.happy else 4.2
        self.happy += (target_happy - self.happy) * min(1.0, dt * rate)

        target_startle = 1.0 if self.jump_active else 0.0
        self.startle += (target_startle - self.startle) * min(1.0, dt * 14.0)

        # Хвост
        if self.jump_active:
            target_tail = -26.0 + math.sin(self.t * 22.0) * 5.0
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

        # Моргание и подёргивание ухом
        if self.t >= self.next_blink:
            self.blink_start = self.t
            self.next_blink = self.t + random.uniform(2.0, 5.5)
        if self.t >= self.next_twitch:
            self.twitch_start = self.t
            self.next_twitch = self.t + random.uniform(2.5, 6.5)

        self.update()

    # ----------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        t = self.t
        blink = 1.0
        if not self.jump_active and self.happy < 0.45:
            bp = (t - self.blink_start) / 0.14
            if 0.0 <= bp <= 1.0:
                blink = max(0.0, 1.0 - math.sin(math.pi * bp))

        ear_twitch = 0.0
        tp = (t - self.twitch_start) / 0.24
        if 0.0 <= tp <= 1.0:
            ear_twitch = 9.0 * math.sin(tp * math.pi) * math.sin(tp * math.pi * 3.0)

        breath = math.sin(t * 2.2)
        squash_x = 1.0 + 0.004 * breath
        squash_y = 1.0 + 0.014 * breath
        head_bob = 1.4 * math.sin(t * 2.2 - 0.5)
        tilt = 0.0
        air = 0.0

        if self.jump_active and self.jump is not None:
            p_j = self.jump_progress
            air = math.sin(math.pi * p_j)
            tilt = self.jump["dir"] * 15.0 * math.sin(math.pi * p_j)
            squash_x = 1.0 + 0.06 * air
            squash_y = 1.0 - 0.045 * air
            head_bob *= (1.0 - air)
        else:
            dl = t - self.landed_at
            if 0.0 <= dl < 0.7:
                s = math.exp(-dl * 11.0) * math.cos(dl * 26.0)
                squash_x *= 1.0 + 0.11 * s
                squash_y *= 1.0 - 0.15 * s

        # Зрачки следят за курсором
        cursor_local = self.mapFromGlobal(QCursor.pos())
        ndx = max(-1.0, min(1.0, (cursor_local.x() - 130) / 85.0))
        ndy = max(-1.0, min(1.0, (cursor_local.y() - 112) / 85.0))
        pupil_dx = ndx * 3.2
        pupil_dy = ndy * 2.4

        draw_cat(
            p,
            self.pal,
            time=t,
            blink=blink,
            happy=self.happy,
            startle=self.startle,
            tail_angle=self.tail_angle,
            ear_twitch=ear_twitch,
            pupil_dx=pupil_dx,
            pupil_dy=pupil_dy,
            squash_x=squash_x,
            squash_y=squash_y,
            tilt=tilt,
            air=air,
            head_bob=head_bob,
        )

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

        # Восклицательный знак при испуге
        if self.jump_active and self.jump is not None:
            p_j = self.jump_progress
            if p_j < 0.85:
                alpha = 255 if p_j < 0.55 else int(255 * (1.0 - (p_j - 0.55) / 0.30))
                pop = 0.55 + 0.45 * min(1.0, p_j / 0.12)
                p.save()
                p.translate(202, 66 - 10 * min(1.0, p_j * 5.0))
                p.rotate(13)
                p.scale(pop, pop)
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
            if self.jump_active:
                event.accept()
                return
            pos = event.position()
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
            pos = event.position()
            dx = pos.x() - self.last_pos.x()
            dy = pos.y() - self.last_pos.y()
            self.moved_dist += math.hypot(dx, dy)
            self.last_pos = QPointF(pos)
            self.last_pet_pos = QPointF(pos)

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
                elif self.petting:
                    self.petting = False
                    self.sound.stop_purr()
                    self.happy_until = self.t + 0.45
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            if self.pressed:
                self.last_pos = QPointF(event.position())
                self._finish_press(cancelled=False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _finish_press(self, cancelled: bool) -> None:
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
        ):
            self._start_jump(click_pos)

    def _start_jump(self, click_local: QPointF) -> None:
        if self.jump_active:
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

        screen = QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else self.screen().availableGeometry()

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

        menu.addSeparator()
        act_reset = menu.addAction("Вернуть кота на место")
        act_reset.triggered.connect(self.reset_position_requested.emit)

        menu.addSeparator()
        act_quit = menu.addAction("Выход")
        act_quit.triggered.connect(self.quit_requested.emit)

        menu.exec(event.globalPos())
        event.accept()
