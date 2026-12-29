"""DesktopCat — котик на рабочем столе Windows.

Запуск из исходников:  python main.py
Сборка exe:            см. build.bat
"""

from __future__ import annotations

import ctypes
import json
import math
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, QRect, QSize, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from beat import MusicListener
from cat_render import WIDGET_H, WIDGET_W, draw_cat
from cat_widget import MENU_STYLE, CatWidget
from icons import make_face_pixmap
from palettes import DEFAULT_PALETTE, PALETTES
from sound import SoundPlayer, assets_dir

APP_NAME = "DesktopCat"
APP_VERSION = "1.4.0"
CONFIG_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"

DIALOG_STYLE = """
QDialog {
    background-color: #FFF9FB;
}
QLabel#title {
    font: 600 16pt "Segoe UI";
    color: #4A2E35;
}
QLabel#section {
    font: 600 11pt "Segoe UI";
    color: #6B4A52;
}
QLabel#hint {
    font: 9.5pt "Segoe UI";
    color: #8A6A72;
}
QLabel#previewCaption {
    font: 9.5pt "Segoe UI";
    color: #8A6A72;
}
QListWidget {
    background: #FFFFFF;
    border: 1px solid #F0D6E0;
    border-radius: 12px;
    outline: none;
    padding: 6px;
    font: 10.5pt "Segoe UI";
    color: #3D2B2B;
}
QListWidget::item {
    border-radius: 8px;
    padding: 4px 6px;
    margin: 2px;
}
QListWidget::item:hover {
    background: #FFF0F5;
}
QListWidget::item:selected {
    background: #FFE0EB;
    color: #3D2B2B;
}
QCheckBox {
    font: 11pt "Segoe UI";
    color: #3D2B2B;
    spacing: 8px;
}
QPushButton#done {
    background: #FF7FA0;
    color: white;
    border: none;
    border-radius: 10px;
    padding: 9px 24px;
    font: 600 10.5pt "Segoe UI";
}
QPushButton#done:hover {
    background: #FF6B90;
}
QPushButton#done:pressed {
    background: #EE5A81;
}
"""


def load_config() -> dict:
    cfg = {"palette": DEFAULT_PALETTE, "sound": True, "dance": True, "pos": None}
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if data.get("palette") in PALETTES:
                    cfg["palette"] = data["palette"]
                cfg["sound"] = bool(data.get("sound", True))
                cfg["dance"] = bool(data.get("dance", True))
                pos = data.get("pos")
                if isinstance(pos, (list, tuple)) and len(pos) == 2:
                    cfg["pos"] = [int(pos[0]), int(pos[1])]
    except (OSError, ValueError, TypeError):
        pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(CONFIG_FILE)
    except OSError:
        pass


def default_position(screen) -> tuple[int, int]:
    avail = screen.availableGeometry()
    x = avail.x() + avail.width() - WIDGET_W - 36
    y = avail.y() + avail.height() - WIDGET_H - 24
    return int(x), int(y)


class CatPreview(QWidget):
    """Анимированный предпросмотр выбранной раскраски в диалоге настроек."""

    def __init__(self, palette_id: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette_id = palette_id
        self.pal = PALETTES.get(palette_id, PALETTES["ginger"])
        self.setFixedSize(230, 250)
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self._next_blink = 2.2
        self._blink_start = -10.0

    def set_palette(self, palette_id: str) -> None:
        if palette_id not in PALETTES:
            palette_id = DEFAULT_PALETTE
        self.palette_id = palette_id
        self.pal = PALETTES[palette_id]
        self.update()

    def _tick(self) -> None:
        self._t += 0.033
        if self._t >= self._next_blink:
            self._blink_start = self._t
            self._next_blink = self._t + 3.2
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        self._timer.start(33)
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        rect = self.rect().adjusted(1, 1, -1, -1)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor("#FFF4F8"))
        grad.setColorAt(1.0, QColor("#FFE6F0"))
        p.setPen(QPen(QColor("#F0D0DC"), 2.0))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 22, 22)

        blink = 1.0
        bp = (self._t - self._blink_start) / 0.14
        if 0.0 <= bp <= 1.0:
            blink = max(0.0, 1.0 - math.sin(math.pi * bp))

        scale = 0.84
        p.save()
        p.translate(self.width() / 2.0 - 130.0 * scale, self.height() / 2.0 - 142.0 * scale + 4.0)
        p.scale(scale, scale)
        draw_cat(
            p,
            self.pal,
            time=self._t,
            blink=blink,
            happy=0.18,
            startle=0.0,
            tail_angle=math.sin(self._t * 2.1) * 6.0,
            squash_x=1.0 + 0.004 * math.sin(self._t * 2.2),
            squash_y=1.0 + 0.014 * math.sin(self._t * 2.2),
            head_bob=1.4 * math.sin(self._t * 2.2 - 0.5),
        )
        p.restore()
        p.end()


class SettingsDialog(QDialog):
    palette_selected = Signal(str)
    sound_toggled = Signal(bool)
    dance_toggled = Signal(bool)

    def __init__(self, palette_id: str, sound_enabled: bool, dance_enabled: bool, icon: QIcon) -> None:
        super().__init__(None)
        self.setWindowTitle("Настройки котика")
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.setModal(False)
        self.setMinimumSize(620, 620)
        self.resize(640, 640)
        self.setStyleSheet(DIALOG_STYLE)

        root = QHBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(20)

        # Левая колонка — предпросмотр
        left = QVBoxLayout()
        left.setSpacing(8)
        self.preview = CatPreview(palette_id, self)
        left.addWidget(self.preview, 0, Qt.AlignHCenter)
        cap = QLabel("Предпросмотр")
        cap.setObjectName("previewCaption")
        cap.setAlignment(Qt.AlignHCenter)
        left.addWidget(cap)
        left.addStretch(1)
        root.addLayout(left)

        # Правая колонка — настройки
        right = QVBoxLayout()
        right.setSpacing(10)

        title = QLabel("Котик на рабочем столе")
        title.setObjectName("title")
        right.addWidget(title)

        section = QLabel("Раскраска")
        section.setObjectName("section")
        right.addWidget(section)

        self.list = QListWidget(self)
        self.list.setIconSize(QSize(40, 40))
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for key, pal in PALETTES.items():
            item = QListWidgetItem(make_face_pixmap(key, 40), pal["name"])
            item.setData(Qt.UserRole, key)
            item.setSizeHint(QSize(0, 46))
            self.list.addItem(item)
        self.list.setFixedHeight(6 * 46 + 26)
        right.addWidget(self.list)

        self.sound_box = QCheckBox("Включить звуки")
        self.sound_box.setChecked(bool(sound_enabled))
        right.addWidget(self.sound_box)

        self.dance_box = QCheckBox("Танцевать под музыку на устройстве")
        self.dance_box.setChecked(bool(dance_enabled))
        right.addWidget(self.dance_box)

        hint = QLabel(
            "Зажмите котика и двигайте мышью — он замурчит. "
            "Клик — испугается и отпрыгнет. Правый клик по коту открывает меню. "
            "Когда на компьютере играет музыка, котик пританцовывает в такт."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        right.addWidget(hint)

        right.addStretch(1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        done = QPushButton("Готово")
        done.setObjectName("done")
        done.setCursor(Qt.PointingHandCursor)
        done.clicked.connect(self.accept)
        bottom.addWidget(done)
        right.addLayout(bottom)

        root.addLayout(right, 1)

        self._select_palette_item(palette_id)
        self.list.currentItemChanged.connect(self._on_item_changed)
        self.sound_box.toggled.connect(self.sound_toggled.emit)
        self.dance_box.toggled.connect(self.dance_toggled.emit)

    def _select_palette_item(self, palette_id: str) -> None:
        blocker = QSignalBlocker(self.list)
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.data(Qt.UserRole) == palette_id:
                self.list.setCurrentRow(i)
                break
        del blocker

    def _on_item_changed(self, current: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if current is None:
            return
        key = current.data(Qt.UserRole)
        if key in PALETTES:
            self.preview.set_palette(key)
            self.palette_selected.emit(key)

    def select_palette(self, palette_id: str) -> None:
        self._select_palette_item(palette_id)
        self.preview.set_palette(palette_id)

    def set_sound_checked(self, checked: bool) -> None:
        blocker = QSignalBlocker(self.sound_box)
        self.sound_box.setChecked(bool(checked))
        del blocker

    def set_dance_checked(self, checked: bool) -> None:
        blocker = QSignalBlocker(self.dance_box)
        self.dance_box.setChecked(bool(checked))
        del blocker


class Controller(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.cfg = load_config()
        self.icon = QIcon(str(assets_dir() / "icon.ico"))
        if not self.icon.isNull():
            self.app.setWindowIcon(self.icon)

        self.sound = SoundPlayer(bool(self.cfg.get("sound", True)))
        self.listener = MusicListener()
        self.dance_enabled = bool(self.cfg.get("dance", True))
        self.cat = CatWidget(self.cfg.get("palette", DEFAULT_PALETTE), self.sound)
        self.cat.set_beat_state(self.listener.state)
        self.cat.set_dance_enabled(self.dance_enabled)
        self.cat.settings_requested.connect(self.open_settings)
        self.cat.sound_set_requested.connect(self.set_sound)
        self.cat.dance_set_requested.connect(self.set_dance)
        self.cat.reset_position_requested.connect(self.reset_position)
        self.cat.quit_requested.connect(self.quit)
        self.cat.position_settled.connect(self._save_position)

        self.settings_dialog: SettingsDialog | None = None
        self._place_cat()

        self._setup_tray()
        if self.dance_enabled:
            self.listener.start()
        self.cat.show()
        self.app.aboutToQuit.connect(self._on_about_to_quit)

    # -------------------------------------------------------------- position
    def _place_cat(self) -> None:
        screen = QApplication.primaryScreen()
        pos = self.cfg.get("pos")
        target: tuple[int, int] | None = None
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            try:
                x, y = int(pos[0]), int(pos[1])
                rect = QRect(x, y, WIDGET_W, WIDGET_H)
                for scr in QApplication.screens():
                    avail = scr.availableGeometry()
                    inter = avail.intersected(rect)
                    if inter.width() >= 120 and inter.height() >= 120:
                        cx = max(avail.left(), min(avail.right() - WIDGET_W + 1, x))
                        cy = max(avail.top(), min(avail.bottom() - WIDGET_H + 1, y))
                        target = (int(cx), int(cy))
                        break
            except (TypeError, ValueError):
                target = None
        if target is None and screen is not None:
            target = default_position(screen)
        if target is not None:
            self.cat.move(*target)

    def reset_position(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        self.cat.relocate_default(*default_position(screen))

    def _save_position(self) -> None:
        self.cfg["pos"] = [int(self.cat.x()), int(self.cat.y())]
        save_config(self.cfg)

    # ------------------------------------------------------------------ tray
    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("Котик на рабочем столе")
        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)

        act_settings = menu.addAction("Настройки…")
        act_settings.triggered.connect(self.open_settings)

        self.tray_sound_action = menu.addAction("Звук")
        self.tray_sound_action.setCheckable(True)
        self.tray_sound_action.setChecked(self.sound.enabled)
        self.tray_sound_action.triggered.connect(self.set_sound)

        self.tray_dance_action = menu.addAction("Танец под музыку")
        self.tray_dance_action.setCheckable(True)
        self.tray_dance_action.setChecked(self.dance_enabled)
        self.tray_dance_action.triggered.connect(self.set_dance)

        menu.addSeparator()
        act_reset = menu.addAction("Вернуть кота на место")
        act_reset.triggered.connect(self.reset_position)

        menu.addSeparator()
        act_quit = menu.addAction("Выход")
        act_quit.triggered.connect(self.quit)

        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_settings()

    # -------------------------------------------------------------- settings
    def open_settings(self) -> None:
        if self.settings_dialog is None:
            self.settings_dialog = SettingsDialog(
                self.cat.palette_id, self.sound.enabled, self.dance_enabled, self.icon
            )
            self.settings_dialog.palette_selected.connect(self.set_palette)
            self.settings_dialog.sound_toggled.connect(self.set_sound)
            self.settings_dialog.dance_toggled.connect(self.set_dance)
        self.settings_dialog.select_palette(self.cat.palette_id)
        self.settings_dialog.set_sound_checked(self.sound.enabled)
        self.settings_dialog.set_dance_checked(self.dance_enabled)
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    def set_palette(self, palette_id: str) -> None:
        if palette_id not in PALETTES:
            return
        self.cat.set_palette(palette_id)
        self.cfg["palette"] = palette_id
        save_config(self.cfg)
        if self.settings_dialog is not None:
            self.settings_dialog.select_palette(palette_id)

    def set_sound(self, enabled: bool) -> None:
        enabled = bool(enabled)
        was_enabled = self.sound.enabled
        self.sound.set_enabled(enabled)
        self.cfg["sound"] = enabled
        save_config(self.cfg)

        blocker = QSignalBlocker(self.tray_sound_action)
        self.tray_sound_action.setChecked(enabled)
        del blocker
        if self.settings_dialog is not None:
            self.settings_dialog.set_sound_checked(enabled)
        if enabled and not was_enabled:
            self.sound.play_meow()

    def set_dance(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.dance_enabled = enabled
        self.cfg["dance"] = enabled
        save_config(self.cfg)
        self.cat.set_dance_enabled(enabled)
        if enabled:
            self.listener.start()
        else:
            self.listener.stop()

        blocker = QSignalBlocker(self.tray_dance_action)
        self.tray_dance_action.setChecked(enabled)
        del blocker
        if self.settings_dialog is not None:
            self.settings_dialog.set_dance_checked(enabled)

    # ------------------------------------------------------------------ quit
    def quit(self) -> None:
        self._save_position()
        self.sound.stop_all()
        self.listener.stop()
        try:
            self.tray.hide()
        except Exception:
            pass
        self.cat.close()
        if self.settings_dialog is not None:
            self.settings_dialog.close()
        self.app.quit()

    def _on_about_to_quit(self) -> None:
        self._save_position()
        self.sound.stop_all()
        self.listener.stop()


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DesktopCat.App.1")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setApplicationDisplayName("Котик на рабочем столе")
    app.setQuitOnLastWindowClosed(False)

    lock_path = Path(tempfile.gettempdir()) / "DesktopCat.lock"
    lock = QLockFile(str(lock_path))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "Котик на рабочем столе", "Котик уже запущен на рабочем столе.")
        return 1

    controller = Controller(app)
    app._controller = controller  # type: ignore[attr-defined]
    app._lock = lock  # type: ignore[attr-defined]
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
