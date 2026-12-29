"""Маленькие иконки-мордочки для списка раскрасок и трея."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from cat_render import _pen
from palettes import PALETTES


def make_face_pixmap(palette_id: str, size: int = 44) -> QPixmap:
    pal = PALETTES.get(palette_id, PALETTES["ginger"])
    scale = 3
    s = size * scale
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(s / 64.0, s / 64.0)

    outline = pal["outline"]

    # Уши
    for left in (True, False):
        p.save()
        if left:
            p.translate(20, 22)
            pts = [(-6, -16), (14, -4), (-8, 6)]
            color = pal["ear_left"]
        else:
            p.translate(44, 22)
            pts = [(6, -16), (-14, -4), (8, 6)]
            color = pal["ear_right"]
        path = QPainterPath()
        path.moveTo(*pts[0])
        path.lineTo(*pts[1])
        path.lineTo(*pts[2])
        path.closeSubpath()
        p.setPen(_pen(outline, 3.0))
        p.setBrush(QColor(color))
        p.drawPath(path)
        p.restore()

    # Голова
    p.setPen(_pen(outline, 3.0))
    p.setBrush(QColor(pal["body"]))
    p.drawEllipse(QRectF(8, 14, 48, 43))

    if pal.get("patches"):
        p.save()
        head = QPainterPath()
        head.addEllipse(QRectF(8, 14, 48, 43))
        p.setClipPath(head)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["patch_left"]))
        p.drawEllipse(QRectF(0, 4, 34, 30))
        p.setBrush(QColor(pal["patch_right"]))
        p.drawEllipse(QRectF(40, 6, 32, 32))
        p.restore()

    if pal.get("mask"):
        p.save()
        p.setClipPath(_ellipse_path(QRectF(8, 14, 48, 43)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["mask"]))
        p.drawEllipse(QRectF(19, 24, 26, 22))
        p.restore()

    # Глаза
    for cx, col in ((24, pal["eye_left"]), (40, pal["eye_right"])):
        p.setPen(_pen(outline, 2.2))
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(cx, 35.5), 5.2, 6.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1F1A20"))
        p.drawEllipse(QPointF(cx, 35.5), 2.2, 4.4)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawEllipse(QPointF(cx - 1.4, 33.4), 1.3, 1.3)

    # Нос и рот
    nose = QPainterPath()
    nose.moveTo(29.5, 43.5)
    nose.lineTo(34.5, 43.5)
    nose.lineTo(32, 46.5)
    nose.closeSubpath()
    p.setPen(_pen(pal["feature"], 1.4))
    p.setBrush(QColor(pal["nose"]))
    p.drawPath(nose)

    p.setPen(_pen(pal["feature"], 2.0))
    p.setBrush(Qt.NoBrush)
    mouth = QPainterPath()
    mouth.moveTo(32, 46.5)
    mouth.quadTo(29, 50.5, 26.2, 48.0)
    mouth.moveTo(32, 46.5)
    mouth.quadTo(35, 50.5, 37.8, 48.0)
    p.drawPath(mouth)

    # Усы
    p.setPen(_pen(pal.get("whisker", pal["feature"]), 1.2, 170))
    p.drawLine(QPointF(16, 43), QPointF(4, 41))
    p.drawLine(QPointF(16, 46), QPointF(3, 47))
    p.drawLine(QPointF(48, 43), QPointF(60, 41))
    p.drawLine(QPointF(48, 46), QPointF(61, 47))

    p.end()
    return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def _ellipse_path(rect: QRectF) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(rect)
    return path


def make_face_icon(palette_id: str, size: int = 44) -> QIcon:
    return QIcon(make_face_pixmap(palette_id, size))
