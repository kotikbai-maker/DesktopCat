"""Отрисовка котика через QPainter (векторная, с прозрачным фоном).

Версия 1.4: мягкие градиенты, пушистые щёчки и хвост, живые глаза с бликами,
подушечки лапок, блик на колокольчике и плавный наклон головы.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

WIDGET_W = 260
WIDGET_H = 260


def _color(value: str, alpha: int = 255) -> QColor:
    c = QColor(value)
    c.setAlpha(alpha)
    return c


def _mix(a: str, b: str, k: float) -> QColor:
    ca = QColor(a)
    cb = QColor(b)
    k = max(0.0, min(1.0, k))
    return QColor(
        int(ca.red() + (cb.red() - ca.red()) * k),
        int(ca.green() + (cb.green() - ca.green()) * k),
        int(ca.blue() + (cb.blue() - ca.blue()) * k),
    )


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
    outer.quadTo(-15, -22, -21, 3)
    outer.quadTo(2, -3, 25, -14)
    outer.quadTo(15, -30, -6, -44)
    outer.closeSubpath()

    grad = QLinearGradient(-8, -44, -8, 0)
    grad.setColorAt(0.0, _mix(ear_color, "#FFFFFF", 0.22))
    grad.setColorAt(0.55, QColor(ear_color))
    grad.setColorAt(1.0, _mix(ear_color, pal["outline"], 0.14))

    p.setPen(_pen(pal["outline"], 2.7))
    p.setBrush(QBrush(grad))
    p.drawPath(outer)

    inner = QPainterPath()
    inner.moveTo(-4, -29)
    inner.quadTo(-8, -16, -10, -5)
    inner.quadTo(3, -9, 15, -13)
    inner.quadTo(8, -22, -4, -29)
    inner.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(pal["ear_inner"]))
    p.drawPath(inner)

    # Нежная шёрстка у основания уха
    p.setPen(_pen(pal["belly"], 1.4, 165))
    p.drawLine(QPointF(-2.5, -17), QPointF(-4.0, -9))
    p.drawLine(QPointF(1.5, -19), QPointF(1.0, -10))
    p.drawLine(QPointF(5.5, -20), QPointF(6.5, -12))

    # Мягкий блик по внешнему краю
    p.setPen(_pen("#FFFFFF", 1.3, 70))
    p.drawLine(QPointF(-5.5, -38.0), QPointF(-15.0, -8.0))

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
    *,
    mirror: float = 1.0,
) -> None:
    feature = pal["feature"]
    outline = pal["outline"]

    if happy > 0.45 and startle < 0.4:
        # Довольный прищур: дуга с ресничкой
        path = QPainterPath()
        path.moveTo(cx - 13.5, cy + 4.5)
        path.quadTo(cx, cy - 13.0, cx + 13.5, cy + 4.5)
        p.setPen(_pen(feature, 3.3))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setPen(_pen(feature, 2.0, 210))
        p.drawLine(QPointF(cx + mirror * 13.5, cy + 4.5), QPointF(cx + mirror * 17.5, cy + 1.0))
        return

    if startle > 0.45:
        # Широко раскрытые от испуга глаза: белок, радужка, крошечный зрачок
        k = max(0.0, min(1.0, (startle - 0.45) / 0.55))
        rx = 13.5 + 1.2 * k
        ry = 15.5 + 1.6 * k
        p.setPen(_pen(outline, 2.4))
        p.setBrush(QColor("#FFFDF8"))
        p.drawEllipse(QPointF(cx, cy), rx, ry)

        px = cx + pupil_dx * 0.30
        py = cy + pupil_dy * 0.30
        iris = QRadialGradient(px - 1.5, py - 2.0, 11.0)
        iris.setColorAt(0.0, _mix(eye_color, "#FFFFFF", 0.30))
        iris.setColorAt(0.7, QColor(eye_color))
        iris.setColorAt(1.0, _mix(eye_color, "#000000", 0.35))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(iris))
        p.drawEllipse(QPointF(px, py), 8.5, 9.5)

        p.setBrush(QColor("#1E1A1E"))
        p.drawEllipse(QPointF(px, py), 3.2, 3.8)
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawEllipse(QPointF(cx - 4.0, cy - 5.5), 2.6, 2.6)
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawEllipse(QPointF(cx + 4.2, cy + 5.0), 1.2, 1.2)
        return

    if blink < 0.18:
        # Закрытый глаз: мягкая дуга
        path = QPainterPath()
        path.moveTo(cx - 12.0, cy + 0.5)
        path.quadTo(cx, cy + 5.8, cx + 12.0, cy + 0.5)
        p.setPen(_pen(feature, 3.0))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        return

    p.save()
    p.translate(cx, cy)
    p.scale(1.0, max(0.12, blink))

    # Внешний контур и лёгкая тень под веком
    p.setPen(_pen(outline, 2.6))
    p.setBrush(QColor("#FFFDF8"))
    p.drawEllipse(QPointF(0, 0), 13.6, 15.6)

    iris = QRadialGradient(-2.5, -3.0, 16.5)
    iris.setColorAt(0.0, _mix(eye_color, "#FFFFFF", 0.42))
    iris.setColorAt(0.55, QColor(eye_color))
    iris.setColorAt(1.0, _mix(eye_color, "#000000", 0.30))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(iris))
    p.drawEllipse(QPointF(0, 0), 11.6, 13.6)

    # Верхнее веко — мягкая полутень
    lid = QPainterPath()
    lid.moveTo(-12.5, -6.0)
    lid.quadTo(0.0, -17.5, 12.5, -6.0)
    lid.quadTo(0.0, -12.5, -12.5, -6.0)
    lid.closeSubpath()
    p.setBrush(_color(pal["outline"], 70))
    p.drawPath(lid)

    # Зрачок (вытянутый, слегка сужается при ярком свете)
    p.setBrush(QColor("#1F1A20"))
    p.drawEllipse(QPointF(pupil_dx, pupil_dy), 5.4, 11.2)
    # Радужка-ободок вокруг зрачка
    p.setPen(QPen(_color("#1F1A20", 110), 1.0))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(pupil_dx, pupil_dy), 6.4, 12.2)
    p.setPen(Qt.NoPen)

    # Блики: крупный сверху, маленький снизу + искорка
    p.setBrush(QColor(255, 255, 255, 238))
    p.drawEllipse(QPointF(pupil_dx - 3.6, pupil_dy - 5.6), 3.2, 3.2)
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawEllipse(QPointF(pupil_dx + 3.4, pupil_dy + 4.6), 1.7, 1.7)
    p.setBrush(QColor(255, 255, 255, 210))
    p.drawEllipse(QPointF(pupil_dx - 5.8, pupil_dy + 1.6), 1.0, 1.0)

    p.restore()


def _body_path() -> QPainterPath:
    body = QPainterPath()
    body.moveTo(130, 122)
    body.cubicTo(168, 122, 183, 152, 184, 186)
    body.cubicTo(185, 216, 165, 229, 130, 229)
    body.cubicTo(95, 229, 75, 216, 76, 186)
    body.cubicTo(77, 152, 92, 122, 130, 122)
    body.closeSubpath()
    return body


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
    ear_twitch_left: float = 0.0,
    ear_twitch_right: float = 0.0,
    pupil_dx: float = 0.0,
    pupil_dy: float = 0.0,
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    tilt: float = 0.0,
    air: float = 0.0,
    head_bob: float = 0.0,
    dangle: float = 0.0,
    draw_shadow: bool = True,
    head_tilt: float = 0.0,
    whisker_sway: float = 0.0,
    paw_knead: float = 0.0,
    purr: float = 0.0,
) -> None:
    """Рисует котика в координатах 260x260. Требует включённого Antialiasing.

    ``dangle`` (0..1) — котика держат на весу: хвост и лапки свешиваются вниз и
    покачиваются, тень на земле исчезает.
    ``head_tilt`` — наклон головы в градусах (котик наклоняет её к курсору).
    ``paw_knead`` (0..1) — передние лапки «месят» при глажке.
    ``purr`` (0..1) — мягкая дрожь удовольствия.
    """
    outline = pal["outline"]
    feature = pal["feature"]
    body_color = pal["body"]
    d = max(0.0, min(1.0, dangle))
    h = max(0.0, min(1.0, happy))
    pr = max(0.0, min(1.0, purr))
    outline_q = QColor(outline)

    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)

    # Мягкая многослойная тень под котом (на весу тени нет)
    if draw_shadow and d < 0.98:
        p.setPen(Qt.NoPen)
        base_a = int(46 * (1.0 - 0.35 * air) * (1.0 - d))
        p.setBrush(QColor(20, 15, 25, int(base_a * 0.35)))
        p.drawEllipse(QRectF(56, 229, 148, 26))
        p.setBrush(QColor(20, 15, 25, int(base_a * 0.55)))
        p.drawEllipse(QRectF(64, 232, 132, 20))
        p.setBrush(QColor(20, 15, 25, base_a))
        p.drawEllipse(QRectF(72, 235, 116, 15))

    p.save()
    # Дыхание / прыжок / приземление — вокруг нижней точки
    p.translate(130, 236)
    p.rotate(tilt)
    p.scale(squash_x, squash_y)
    p.translate(-130, -236)

    # Лёгкая дрожь мурчания: сдвигаем всё тело на доли пикселя
    if pr > 0.01:
        p.translate(math.sin(time * 25.0 * math.tau * 0.2) * 0.65 * pr,
                    math.cos(time * 25.0 * math.tau * 0.2 + 0.7) * 0.45 * pr)

    # --- Хвост ---
    tail_color = pal.get("tail_color", body_color)
    tail_sway = math.sin(time * 4.6) * (2.0 + 3.0 * d) if d > 0.02 else 0.0
    p.save()
    p.translate(170, 214)
    p.rotate(tail_angle)
    if d > 0.02:
        # На весу хвост свисает вниз и тихонько покачивается
        tail_path = QPainterPath()
        tail_path.moveTo(0, 0)
        tail_path.cubicTo(12.0, 8.0, 12.0 + tail_sway, 24.0, 3.0 + tail_sway * 1.5, 38.0 + 3.0 * d)
        tip_x, tip_y = 3.0 + tail_sway * 1.5, 38.0 + 3.0 * d
        tip_angle = 4.0
        grad_start, grad_end = (10.0, 0.0), (3.0, 40.0)
    else:
        tail_path = QPainterPath()
        tail_path.moveTo(0, 0)
        tail_path.cubicTo(26, 6, 52, -12, 46, -62)
        tip_x, tip_y = 46.0, -62.0
        tip_angle = -10.0
        grad_start, grad_end = (12.0, 0.0), (50.0, -62.0)

    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(outline, 22.4))
    p.drawPath(tail_path)

    tgrad = QLinearGradient(grad_start[0], grad_start[1], grad_end[0], grad_end[1])
    tgrad.setColorAt(0.0, QColor(tail_color))
    tgrad.setColorAt(0.6, _mix(tail_color, "#FFFFFF", 0.06))
    tgrad.setColorAt(1.0, _mix(tail_color, "#FFFFFF", 0.16))
    p.setPen(QPen(QBrush(tgrad), 17.0, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(tail_path)

    # Мягкий блик вдоль хвоста
    p.setPen(_pen("#FFFFFF", 2.2, 55))
    hi_path = QPainterPath()
    if d > 0.02:
        hi_path.moveTo(4.0, 10.0)
        hi_path.quadTo(7.0, 22.0, 4.0 + tail_sway, 32.0)
    else:
        hi_path.moveTo(10.0, 2.0)
        hi_path.cubicTo(28.0, 7.0, 43.0, -8.0, 43.0, -32.0)
    p.setBrush(Qt.NoBrush)
    p.drawPath(hi_path)

    if pal.get("tail_tip"):
        p.save()
        p.translate(tip_x, tip_y)
        p.rotate(tip_angle)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["tail_tip"]))
        p.drawEllipse(QPointF(0.0, 0.0), 8.8, 8.8)
        p.setBrush(_color("#FFFFFF", 45))
        p.drawEllipse(QPointF(-2.6, -2.8), 3.0, 2.4)
        p.restore()
    else:
        # Пушистый кончик: маленькие прядки
        p.setPen(_pen(tail_color, 3.0))
        if d > 0.02:
            p.drawLine(QPointF(tip_x - 3.0, tip_y + 6.0), QPointF(tip_x - 5.0, tip_y + 10.0))
            p.drawLine(QPointF(tip_x + 1.0, tip_y + 7.0), QPointF(tip_x + 1.5, tip_y + 11.0))
        else:
            p.drawLine(QPointF(tip_x - 5.0, tip_y + 2.0), QPointF(tip_x - 7.0, tip_y - 4.0))
            p.drawLine(QPointF(tip_x + 3.0, tip_y - 4.0), QPointF(tip_x + 3.0, tip_y - 9.0))
    p.restore()

    # --- Тело ---
    body = _body_path()
    body_fill = QLinearGradient(85, 122, 180, 230)
    body_fill.setColorAt(0.0, _mix(body_color, "#FFFFFF", 0.18))
    body_fill.setColorAt(0.45, QColor(body_color))
    body_fill.setColorAt(1.0, _mix(body_color, pal["outline"], 0.10))

    p.setPen(_pen(outline, 2.6))
    p.setBrush(QBrush(body_fill))
    p.drawPath(body)

    if pal.get("patches"):
        p.save()
        p.setClipPath(body)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["patch_left"]))
        p.drawEllipse(QRectF(54, 168, 78, 78))
        p.setBrush(QColor(pal["patch_right"]))
        p.drawEllipse(QRectF(146, 178, 66, 72))
        # Мягкая тень по нижнему краю тела
        p.setBrush(QColor(20, 12, 20, 30))
        p.drawEllipse(QRectF(62, 206, 136, 40))
        p.restore()
        p.setPen(_pen(outline, 2.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(body)
    else:
        # Лёгкая объёмная тень у основания (внутри контура)
        p.save()
        p.setClipPath(body)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 12, 20, 26))
        p.drawEllipse(QRectF(58, 204, 144, 46))
        p.restore()

    # Полоски на боках
    if pal.get("striped"):
        p.save()
        p.setClipPath(body)
        p.setPen(_pen(pal["stripe"], 4.6, 170))
        p.drawArc(QRectF(70, 150, 34, 30), 150 * 16, 70 * 16)
        p.drawArc(QRectF(156, 152, 34, 30), -40 * 16, 70 * 16)
        p.drawArc(QRectF(66, 176, 34, 30), 150 * 16, 60 * 16)
        p.drawArc(QRectF(160, 178, 34, 30), -30 * 16, 60 * 16)
        p.restore()

    # Светлое брюшко с градиентом и пушинкой
    belly_fill = QRadialGradient(128, 182, 36)
    belly_fill.setColorAt(0.0, _mix(pal["belly"], "#FFFFFF", 0.35))
    belly_fill.setColorAt(1.0, QColor(pal["belly"]))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(belly_fill))
    p.drawEllipse(QRectF(103, 164, 54, 56))
    p.setPen(_pen(pal["belly"], 1.6, 150))
    p.drawArc(QRectF(112, 178, 14, 14), 20 * 16, 110 * 16)
    p.drawArc(QRectF(124, 182, 14, 14), 50 * 16, 110 * 16)
    p.drawArc(QRectF(136, 178, 14, 14), 50 * 16, 110 * 16)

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
            p.setBrush(_mix(body_color, "#FFFFFF", 0.08))
            p.drawRoundedRect(leg, 8.5, 8.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(paw_color))
            p.drawRoundedRect(QRectF(-6.0, leg.height() - 11.0, 12.0, 8.5), 4.2, 4.2)
            p.restore()

    # Задние лапки (бедра) с объёмным градиентом
    for rect in (QRectF(64, 178, 55, 52), QRectF(141, 178, 55, 52)):
        g = QRadialGradient(rect.center().x() - 8, rect.center().y() - 10, 40)
        g.setColorAt(0.0, _mix(body_color, "#FFFFFF", 0.18))
        g.setColorAt(1.0, QColor(body_color))
        p.setPen(_pen(outline, 2.6))
        p.setBrush(QBrush(g))
        p.drawEllipse(rect)

    # Передние лапки
    if d > 0.02:
        # На весу: вытянуты вниз, покачиваются, видны розовые подушечки
        hang = 24.0 * d
        for cx, phase, side in ((108.0, 0.0, -1.0), (152.0, 1.5, 1.0)):
            swing = math.sin(time * 5.4 + phase) * 6.0 * d
            p.save()
            p.translate(cx, 208.0)
            p.rotate(side * 3.0 * d + swing)
            leg = QRectF(-9.5, 0.0, 19.0, 22.0 + hang)
            p.setPen(_pen(outline, 2.6))
            p.setBrush(_mix(body_color, "#FFFFFF", 0.08))
            p.drawRoundedRect(leg, 9.5, 9.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(paw_color))
            p.drawRoundedRect(QRectF(-6.5, leg.height() - 12.0, 13.0, 9.5), 4.7, 4.7)
            # Подушечки лапки
            pad = _mix(pal["blush"], "#FF9DB1", 0.5)
            p.setBrush(pad)
            p.drawEllipse(QPointF(0.0, leg.height() - 5.2), 3.4, 2.4)
            p.drawEllipse(QPointF(-3.6, leg.height() - 9.0), 1.4, 1.5)
            p.drawEllipse(QPointF(0.0, leg.height() - 10.0), 1.4, 1.5)
            p.drawEllipse(QPointF(3.6, leg.height() - 9.0), 1.4, 1.5)
            p.restore()
    else:
        # Обычные передние лапки; при глажке «месят» по очереди
        for i, rect in enumerate((QRectF(93, 214, 39, 24), QRectF(128, 214, 39, 24))):
            lift = 0.0
            if paw_knead > 0.01:
                ph = time * 5.2 + (math.pi if i else 0.0)
                lift = max(0.0, math.sin(ph)) * 2.2 * paw_knead
            r = QRectF(rect.x(), rect.y() - lift, rect.width(), rect.height())
            g = QLinearGradient(r.x(), r.y(), r.x(), r.bottom())
            g.setColorAt(0.0, _mix(paw_color, "#FFFFFF", 0.16))
            g.setColorAt(1.0, QColor(paw_color))
            p.setPen(_pen(outline, 2.6))
            p.setBrush(QBrush(g))
            p.drawEllipse(r)

        p.setPen(_pen(feature, 1.6, 150))
        for x in (105, 120, 140, 155):
            p.drawLine(QPointF(x, 225), QPointF(x, 234))
        # Мягкие блики на лапках
        p.setPen(_pen("#FFFFFF", 1.6, 70))
        p.drawArc(QRectF(100, 218, 20, 14), 30 * 16, 100 * 16)
        p.drawArc(QRectF(136, 218, 20, 14), 30 * 16, 100 * 16)

    # Ошейник (лента) с бликом и градиентом
    collar_rect = QRectF(93, 148, 74, 17)
    cg = QLinearGradient(0, 148, 0, 165)
    cg.setColorAt(0.0, _mix(pal["collar"], "#FFFFFF", 0.22))
    cg.setColorAt(0.5, QColor(pal["collar"]))
    cg.setColorAt(1.0, _mix(pal["collar"], "#000000", 0.18))
    p.setPen(_pen(outline, 2.2))
    p.setBrush(QBrush(cg))
    p.drawRoundedRect(collar_rect, 8.5, 8.5)
    p.setPen(_pen("#FFFFFF", 1.2, 60))
    p.drawLine(QPointF(102, 152.5), QPointF(158, 152.5))

    # --- Голова ---
    p.save()
    p.translate(0, head_bob)
    if abs(head_tilt) > 0.01:
        p.translate(130.0, 152.0)
        p.rotate(head_tilt)
        p.translate(-130.0, -152.0)
    if pr > 0.01:
        p.translate(0.0, math.sin(time * 5.0 * math.tau * 0.2) * 0.5 * pr)

    flatten = 30.0 * startle
    _draw_ear(p, pal, True, -flatten + ear_twitch + ear_twitch_left)
    _draw_ear(p, pal, False, flatten - ear_twitch * 0.6 + ear_twitch_right)

    head = QPainterPath()
    head.addEllipse(QRectF(69, 55, 122, 105))

    head_fill = QRadialGradient(108, 82, 92)
    head_fill.setColorAt(0.0, _mix(body_color, "#FFFFFF", 0.24))
    head_fill.setColorAt(0.55, QColor(body_color))
    head_fill.setColorAt(1.0, _mix(body_color, pal["outline"], 0.10))

    p.setPen(_pen(outline, 2.6))
    p.setBrush(QBrush(head_fill))
    p.drawPath(head)

    if pal.get("mask") or pal.get("patches"):
        p.save()
        p.setClipPath(head)
        p.setPen(Qt.NoPen)
        if pal.get("mask"):
            mg = QRadialGradient(130, 124, 46)
            mg.setColorAt(0.0, _mix(pal["mask"], "#000000", 0.10))
            mg.setColorAt(1.0, QColor(pal["mask"]))
            p.setBrush(QBrush(mg))
            p.drawEllipse(QRectF(86, 88, 88, 72))
        if pal.get("patches"):
            p.setBrush(QColor(pal["patch_left"]))
            p.drawEllipse(QRectF(54, 48, 72, 66))
            p.setBrush(QColor(pal["patch_right"]))
            p.drawEllipse(QRectF(164, 52, 66, 76))
        # Мягкая тень под подбородком
        p.setBrush(QColor(20, 12, 20, 26))
        p.drawEllipse(QRectF(80, 140, 100, 28))
        p.restore()
        p.setPen(_pen(outline, 2.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(head)

    # Полоски на лбу — мягкие, с закруглениями
    if pal.get("striped"):
        p.setPen(_pen(pal["stripe"], 5.0, 225))
        p.drawLine(QPointF(130, 67), QPointF(130, 85))
        p.drawLine(QPointF(114, 72), QPointF(119, 87))
        p.drawLine(QPointF(146, 72), QPointF(141, 87))
        p.drawLine(QPointF(77, 114), QPointF(87, 116))
        p.drawLine(QPointF(183, 114), QPointF(173, 116))

    # Пушистые щёчки (мех по бокам головы)
    p.setPen(_pen(outline, 2.0))
    p.setBrush(QColor(body_color))
    for side in (-1.0, 1.0):
        cx0 = 130.0 + side * 57.0
        for k, (dy, dx) in enumerate(((-4.0, 7.0), (3.0, 9.5), (10.0, 7.0))):
            tuft = QPainterPath()
            tuft.moveTo(cx0, 122.0 + dy)
            tuft.quadTo(cx0 + side * dx * 0.6, 122.0 + dy + 1.5, cx0 + side * dx, 122.0 + dy + 5.5)
            tuft.quadTo(cx0 + side * dx * 0.45, 122.0 + dy + 5.5, cx0, 122.0 + dy + 8.5)
            tuft.closeSubpath()
            p.drawPath(tuft)

    # Глаза
    _draw_eye(
        p, pal, 106, 112, pal["eye_left"],
        happy, startle, blink, pupil_dx, pupil_dy, mirror=-1.0,
    )
    _draw_eye(
        p, pal, 154, 112, pal["eye_right"],
        happy, startle, blink, pupil_dx, pupil_dy, mirror=1.0,
    )

    # Мордочка (мягкий объём)
    muzzle = QRadialGradient(126, 132, 30)
    muzzle.setColorAt(0.0, _mix(pal["belly"], "#FFFFFF", 0.25))
    muzzle.setColorAt(1.0, QColor(pal["belly"]))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(muzzle))
    p.drawEllipse(QRectF(107, 121, 46, 30))

    # Нос с градиентом и бликом
    nose_path = QPainterPath()
    nose_path.moveTo(123.5, 127)
    nose_path.quadTo(130, 125.8, 136.5, 127)
    nose_path.lineTo(130, 134)
    nose_path.closeSubpath()
    ng = QLinearGradient(0, 126, 0, 134)
    ng.setColorAt(0.0, _mix(pal["nose"], "#FFFFFF", 0.35))
    ng.setColorAt(1.0, QColor(pal["nose"]))
    p.setPen(_pen(feature, 1.6))
    p.setBrush(QBrush(ng))
    p.drawPath(nose_path)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(127.4, 128.6), 1.5, 1.0)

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
        tongue = QLinearGradient(0, 140, 0, 149)
        tongue.setColorAt(0.0, QColor("#F27C8E"))
        tongue.setColorAt(1.0, QColor("#FFA3B5"))
        p.setBrush(QBrush(tongue))
        p.drawEllipse(QRectF(123.5, 141.0, 13, 9.5))
        p.restore()
        # Крошечные зубки-клычки
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawPolygon([QPointF(124.5, 136.0), QPointF(127.2, 136.0), QPointF(125.8, 139.2)])
        p.drawPolygon([QPointF(132.8, 136.0), QPointF(135.5, 136.0), QPointF(134.2, 139.2)])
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
        # Кончик языка при довольстве
        if happy > 0.2:
            p.setPen(Qt.NoPen)
            p.setBrush(_color("#FF9AAF", int(160 * min(1.0, happy))))
            p.drawEllipse(QRectF(126.5, 141.2, 7.0, 4.2))

    # Румянец с мягким свечением и штрихами
    if happy > 0.02:
        for rx in (82.0, 158.0):
            blush = QRadialGradient(rx + 10.0, 138.0, 13.0)
            blush.setColorAt(0.0, _color(pal["blush"], int(130 * min(1.0, happy))))
            blush.setColorAt(1.0, _color(pal["blush"], 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(blush))
            p.drawEllipse(QRectF(rx - 3, 131, 26, 15))
    # Румянец с мягким свечением
    whisker = pal.get("whisker", feature)
    sway = whisker_sway + pr * math.sin(time * 9.0) * 1.5
    lift = -1.6 * h
    p.setPen(_pen(whisker, 1.5, 190))
    for i, (y1, y2) in enumerate(((130, 123), (136, 136), (142, 150))):
        dy = (i - 1) * sway
        p.drawLine(QPointF(92, y1 + lift), QPointF(59 - abs(sway) * 0.4, y2 + dy + lift))
        p.drawLine(QPointF(168, y1 + lift), QPointF(201 + abs(sway) * 0.4, y2 + dy + lift))
    # Точки у основания усов
    p.setPen(Qt.NoPen)
    p.setBrush(_color(whisker, 90))
    for wx in (92.5, 167.5):
        for y1 in (130.0, 136.0, 142.0):
            p.drawEllipse(QPointF(wx, y1 + lift), 1.0, 1.0)

    p.restore()  # head group

    # Колокольчик на ошейнике с объёмом и бликом
    bell = QRadialGradient(127.0, 164.5, 12.0)
    bell.setColorAt(0.0, _mix(pal["bell"], "#FFFFFF", 0.55))
    bell.setColorAt(0.55, QColor(pal["bell"]))
    bell.setColorAt(1.0, _mix(pal["bell"], pal["outline"], 0.35))
    p.setPen(_pen(outline, 2.0))
    p.setBrush(QBrush(bell))
    p.drawEllipse(QPointF(130, 168), 8.0, 8.0)
    p.setPen(_pen(feature, 1.5, 190))
    p.drawLine(QPointF(122.5, 168), QPointF(137.5, 168))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 225))
    p.drawEllipse(QPointF(127.2, 164.8), 2.2, 2.2)
    # Крошечная искорка на колокольчике
    tw = 0.5 + 0.5 * math.sin(time * 3.1)
    p.setBrush(QColor(255, 255, 255, int(90 + 120 * tw)))
    p.drawEllipse(QPointF(133.6, 165.4), 1.0, 1.0)

    p.restore()  # cat transform
    p.restore()
