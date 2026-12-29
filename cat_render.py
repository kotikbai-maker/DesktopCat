"""Отрисовка котика через QPainter (векторная, с прозрачным фоном)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

WIDGET_W = 260
WIDGET_H = 260


def _color(value: str, alpha: int = 255) -> QColor:
    c = QColor(value)
    c.setAlpha(alpha)
    return c


def _pen(value: str, width: float, alpha: int = 255) -> QPen:
    return QPen(
        _color(value, alpha),
        width,
        Qt.SolidLine,
        Qt.RoundCap,
        Qt.RoundJoin,
    )


def _draw_ear(p: QPainter, pal: dict, left: bool, angle: float) -> None:
    """Рисует ухо. Угол: отрицательный — левое ухо прижато, положительный — правое."""
    pivot_x = 88.0 if left else 172.0
    pivot_y = 76.0
    sign = 1.0 if left else -1.0

    p.save()
    p.translate(pivot_x, pivot_y)
    p.rotate(angle)
    p.scale(sign, 1.0)

    ear_color = pal["ear_left"] if left else pal["ear_right"]
    outer = QPainterPath()
    outer.moveTo(-6, -44)
    outer.lineTo(-21, 3)
    outer.lineTo(25, -14)
    outer.closeSubpath()

    p.setPen(_pen(pal["outline"], 2.6))
    p.setBrush(QColor(ear_color))
    p.drawPath(outer)

    inner = QPainterPath()
    inner.moveTo(-4, -29)
    inner.lineTo(-10, -5)
    inner.lineTo(15, -13)
    inner.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(pal["ear_inner"]))
    p.drawPath(inner)

    p.restore()


def _draw_eye(
    p: QPainter,
    pal: dict,
    cx: float,
    cy: float,
    eye_color: str,
    happy: float,
    startle: float,
    blink: float,
    pupil_dx: float,
    pupil_dy: float,
) -> None:
    feature = pal["feature"]
    outline = pal["outline"]

    if happy > 0.45 and startle < 0.4:
        path = QPainterPath()
        path.moveTo(cx - 13, cy + 4)
        path.quadTo(cx, cy - 12, cx + 13, cy + 4)
        p.setPen(_pen(feature, 3.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        return

    if startle > 0.45:
        p.setPen(_pen(outline, 2.4))
        p.setBrush(QColor("#FFFDF8"))
        p.drawEllipse(QPointF(cx, cy), 13.5, 15.5)

        px = cx + pupil_dx * 0.3
        py = cy + pupil_dy * 0.3
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(eye_color))
        p.drawEllipse(QPointF(px, py), 8.5, 9.5)
        p.setBrush(QColor("#1E1A1E"))
        p.drawEllipse(QPointF(px, py), 3.6, 4.2)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawEllipse(QPointF(cx - 3.5, cy - 5.0), 2.5, 2.5)
        return

    if blink < 0.18:
        path = QPainterPath()
        path.moveTo(cx - 12, cy)
        path.quadTo(cx, cy + 5, cx + 12, cy)
        p.setPen(_pen(feature, 3.0))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        return

    p.save()
    p.translate(cx, cy)
    p.scale(1.0, max(0.12, blink))
    p.setPen(_pen(outline, 2.6))
    p.setBrush(QColor(eye_color))
    p.drawEllipse(QPointF(0, 0), 13.0, 15.0)

    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1F1A20"))
    p.drawEllipse(QPointF(pupil_dx, pupil_dy), 5.4, 11.2)
    p.setBrush(QColor(255, 255, 255, 235))
    p.drawEllipse(QPointF(pupil_dx - 3.4, pupil_dy - 5.2), 3.0, 3.0)
    p.setBrush(QColor(255, 255, 255, 180))
    p.drawEllipse(QPointF(pupil_dx + 3.2, pupil_dy + 4.2), 1.6, 1.6)
    p.restore()


def draw_cat(
    p: QPainter,
    pal: dict,
    *,
    time: float = 0.0,
    blink: float = 1.0,
    happy: float = 0.0,
    startle: float = 0.0,
    tail_angle: float = 0.0,
    ear_twitch: float = 0.0,
    pupil_dx: float = 0.0,
    pupil_dy: float = 0.0,
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    tilt: float = 0.0,
    air: float = 0.0,
    head_bob: float = 0.0,
    dangle: float = 0.0,
    draw_shadow: bool = True,
) -> None:
    """Рисует котика в координатах 260x260. Требует включённого Antialiasing.

    ``dangle`` (0..1) — котика держат на весу: хвост и лапки свешиваются вниз и
    покачиваются, тень на земле исчезает.
    """
    outline = pal["outline"]
    feature = pal["feature"]
    body_color = pal["body"]
    d = max(0.0, min(1.0, dangle))

    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)

    # Мягкая тень под котом (на весу тени нет)
    if draw_shadow and d < 0.98:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 15, 25, int(46 * (1.0 - 0.35 * air) * (1.0 - d))))
        p.drawEllipse(QRectF(70, 235, 120, 16))

    p.save()
    # Дыхание / прыжок / приземление — вокруг нижней точки
    p.translate(130, 236)
    p.rotate(tilt)
    p.scale(squash_x, squash_y)
    p.translate(-130, -236)

    # --- Хвост ---
    p.save()
    p.translate(170, 214)
    tail_color = pal.get("tail_color", body_color)
    if d > 0.02:
        # На весу хвост свисает вниз и тихонько покачивается
        sway = math.sin(time * 4.6) * (2.0 + 3.0 * d)
        p.rotate(tail_angle)
        tail_path = QPainterPath()
        tail_path.moveTo(0, 0)
        tail_path.cubicTo(12.0, 8.0, 12.0 + sway, 24.0, 3.0 + sway * 1.5, 38.0 + 3.0 * d)
        tip_x, tip_y = 3.0 + sway * 1.5, 38.0 + 3.0 * d
    else:
        p.rotate(tail_angle)
        tail_path = QPainterPath()
        tail_path.moveTo(0, 0)
        tail_path.cubicTo(26, 6, 52, -12, 46, -62)
        tip_x, tip_y = 46.0, -62.0

    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(outline, 22.0))
    p.drawPath(tail_path)
    p.setPen(_pen(tail_color, 17.0))
    p.drawPath(tail_path)

    if pal.get("tail_tip"):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["tail_tip"]))
        p.drawEllipse(QPointF(tip_x, tip_y), 8.5, 8.5)
    p.restore()

    # --- Тело ---
    body = QPainterPath()
    body.moveTo(130, 122)
    body.cubicTo(168, 122, 183, 152, 184, 186)
    body.cubicTo(185, 216, 165, 229, 130, 229)
    body.cubicTo(95, 229, 75, 216, 76, 186)
    body.cubicTo(77, 152, 92, 122, 130, 122)
    body.closeSubpath()

    p.setPen(_pen(outline, 2.6))
    p.setBrush(QColor(body_color))
    p.drawPath(body)

    if pal.get("patches"):
        p.save()
        p.setClipPath(body)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["patch_left"]))
        p.drawEllipse(QRectF(54, 168, 78, 78))
        p.setBrush(QColor(pal["patch_right"]))
        p.drawEllipse(QRectF(146, 178, 66, 72))
        p.restore()
        p.setPen(_pen(outline, 2.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(body)

    # Светлое брюшко
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(pal["belly"]))
    p.drawEllipse(QRectF(103, 164, 54, 56))

    paw_color = pal.get("paw", body_color)

    # Задние лапки на весу: свешиваются из-под бёдер и болтают лапками
    if d > 0.02:
        hang = 23.0 * d
        for cx, phase, side in ((82.0, 0.0, -1.0), (178.0, 1.7, 1.0)):
            swing = math.sin(time * 6.2 + phase) * 7.0 * d
            p.save()
            p.translate(cx, 212.0)
            p.rotate(side * 5.0 * d + swing)
            leg = QRectF(-8.5, 0.0, 17.0, 18.0 + hang)
            p.setPen(_pen(outline, 2.6))
            p.setBrush(QColor(body_color))
            p.drawRoundedRect(leg, 8.5, 8.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(paw_color))
            p.drawRoundedRect(QRectF(-6.0, leg.height() - 11.0, 12.0, 8.5), 4.2, 4.2)
            p.restore()

    # Задние лапки (бедра)
    for rect in (QRectF(64, 178, 55, 52), QRectF(141, 178, 55, 52)):
        p.setPen(_pen(outline, 2.6))
        p.setBrush(QColor(body_color))
        p.drawEllipse(rect)

    if d > 0.02:
        # Передние лапки на весу: вытянуты вниз и покачиваются
        hang = 24.0 * d
        for cx, phase, side in ((108.0, 0.0, -1.0), (152.0, 1.5, 1.0)):
            swing = math.sin(time * 5.4 + phase) * 6.0 * d
            p.save()
            p.translate(cx, 208.0)
            p.rotate(side * 3.0 * d + swing)
            leg = QRectF(-9.5, 0.0, 19.0, 22.0 + hang)
            p.setPen(_pen(outline, 2.6))
            p.setBrush(QColor(body_color))
            p.drawRoundedRect(leg, 9.5, 9.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(paw_color))
            p.drawRoundedRect(QRectF(-6.5, leg.height() - 12.0, 13.0, 9.5), 4.7, 4.7)
            p.setPen(_pen(feature, 1.5, 150))
            p.drawLine(QPointF(-2.4, leg.height() - 6.2), QPointF(-2.4, leg.height() - 2.0))
            p.drawLine(QPointF(2.4, leg.height() - 6.2), QPointF(2.4, leg.height() - 2.0))
            p.restore()
    else:
        # Обычные передние лапки
        for rect in (QRectF(93, 214, 39, 24), QRectF(128, 214, 39, 24)):
            p.setPen(_pen(outline, 2.6))
            p.setBrush(QColor(paw_color))
            p.drawEllipse(rect)

        p.setPen(_pen(feature, 1.6, 150))
        for x in (105, 120, 140, 155):
            p.drawLine(QPointF(x, 225), QPointF(x, 234))

    # Ошейник (лента)
    p.setPen(_pen(outline, 2.2))
    p.setBrush(QColor(pal["collar"]))
    p.drawRoundedRect(QRectF(93, 148, 74, 17), 8.5, 8.5)

    # --- Голова (слегка покачивается при дыхании) ---
    p.save()
    p.translate(0, head_bob)

    flatten = 30.0 * startle
    _draw_ear(p, pal, True, -flatten + ear_twitch)
    _draw_ear(p, pal, False, flatten - ear_twitch * 0.6)

    head = QPainterPath()
    head.addEllipse(QRectF(69, 55, 122, 105))

    p.setPen(_pen(outline, 2.6))
    p.setBrush(QColor(body_color))
    p.drawPath(head)

    if pal.get("mask") or pal.get("patches"):
        p.save()
        p.setClipPath(head)
        p.setPen(Qt.NoPen)
        if pal.get("mask"):
            p.setBrush(QColor(pal["mask"]))
            p.drawEllipse(QRectF(86, 88, 88, 72))
        if pal.get("patches"):
            p.setBrush(QColor(pal["patch_left"]))
            p.drawEllipse(QRectF(54, 48, 72, 66))
            p.setBrush(QColor(pal["patch_right"]))
            p.drawEllipse(QRectF(164, 52, 66, 76))
        p.restore()
        p.setPen(_pen(outline, 2.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(head)

    # Полоски на лбу
    if pal.get("striped"):
        p.setPen(_pen(pal["stripe"], 5.2, 235))
        p.drawLine(QPointF(130, 68), QPointF(130, 86))
        p.drawLine(QPointF(114, 73), QPointF(119, 88))
        p.drawLine(QPointF(146, 73), QPointF(141, 88))
        p.drawLine(QPointF(77, 115), QPointF(87, 117))
        p.drawLine(QPointF(183, 115), QPointF(173, 117))

    # Глаза
    _draw_eye(
        p, pal, 106, 112, pal["eye_left"],
        happy, startle, blink, pupil_dx, pupil_dy,
    )
    _draw_eye(
        p, pal, 154, 112, pal["eye_right"],
        happy, startle, blink, pupil_dx, pupil_dy,
    )

    # Мордочка
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(pal["belly"]))
    p.drawEllipse(QRectF(107, 122, 46, 29))

    # Нос
    nose_path = QPainterPath()
    nose_path.moveTo(124, 127)
    nose_path.lineTo(136, 127)
    nose_path.lineTo(130, 134)
    nose_path.closeSubpath()
    p.setPen(_pen(feature, 1.7))
    p.setBrush(QColor(pal["nose"]))
    p.drawPath(nose_path)

    # Рот
    if happy > 0.5 and startle < 0.4:
        mouth = QPainterPath()
        mouth.addEllipse(QRectF(120.5, 134.5, 19, 13.5))
        p.setPen(_pen(feature, 2.0))
        p.setBrush(QColor("#7E3140"))
        p.drawPath(mouth)
        p.save()
        p.setClipPath(mouth)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F27C8E"))
        p.drawEllipse(QRectF(123.5, 141.0, 13, 9.5))
        p.restore()
    elif startle > 0.45:
        p.setPen(_pen(feature, 2.0))
        p.setBrush(QColor("#7E3140"))
        p.drawEllipse(QPointF(130, 142), 4.8, 6.5)
    else:
        mouth = QPainterPath()
        mouth.moveTo(130, 134)
        mouth.lineTo(130, 139)
        mouth.quadTo(123, 146, 116, 139)
        mouth.moveTo(130, 139)
        mouth.quadTo(137, 146, 144, 139)
        p.setPen(_pen(feature, 2.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(mouth)

    # Румянец
    if happy > 0.02:
        p.setPen(Qt.NoPen)
        p.setBrush(_color(pal["blush"], int(120 * min(1.0, happy))))
        p.drawEllipse(QRectF(82, 133, 20, 10))
        p.drawEllipse(QRectF(158, 133, 20, 10))

    # Усы
    whisker = pal.get("whisker", feature)
    p.setPen(_pen(whisker, 1.5, 190))
    for y1, y2 in ((130, 123), (136, 136), (142, 150)):
        p.drawLine(QPointF(92, y1), QPointF(59, y2))
        p.drawLine(QPointF(168, y1), QPointF(201, y2))

    p.restore()  # head group

    # Колокольчик на ошейнике
    p.setPen(_pen(outline, 2.0))
    p.setBrush(QColor(pal["bell"]))
    p.drawEllipse(QPointF(130, 168), 8.0, 8.0)
    p.setPen(_pen(feature, 1.5, 190))
    p.drawLine(QPointF(122.5, 168), QPointF(137.5, 168))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawEllipse(QPointF(127.2, 165.0), 2.1, 2.1)

    p.restore()  # cat transform
    p.restore()
