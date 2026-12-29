package com.kotikbai.desktopcat;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;

/**
 * Порт отрисовки котика из cat_render.py (Qt) на android.graphics.Canvas.
 * Координаты — логические 260x260, как в desktop-версии.
 */
public final class CatRenderer {

    public static final float W = 260f;
    public static final float H = 260f;

    private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();
    private final Path bodyPath = new Path();
    private final Path headPath = new Path();
    private final Path tailPath = new Path();
    private final Path tmp = new Path();
    private final Path earPath = new Path();

    private Paint fill(int color) {
        fillPaint.setStyle(Paint.Style.FILL);
        fillPaint.setColor(color);
        return fillPaint;
    }

    private Paint stroke(int color, float width) {
        strokePaint.setStyle(Paint.Style.STROKE);
        strokePaint.setColor(color);
        strokePaint.setStrokeWidth(width);
        strokePaint.setStrokeCap(Paint.Cap.ROUND);
        strokePaint.setStrokeJoin(Paint.Join.ROUND);
        return strokePaint;
    }

    private void oval(Canvas c, Paint p, float x, float y, float w, float h) {
        rect.set(x, y, x + w, y + h);
        c.drawOval(rect, p);
    }

    private void ovalC(Canvas c, Paint p, float cx, float cy, float rx, float ry) {
        rect.set(cx - rx, cy - ry, cx + rx, cy + ry);
        c.drawOval(rect, p);
    }

    private void roundRect(Canvas c, Paint p, float x, float y, float w, float h, float rx, float ry) {
        rect.set(x, y, x + w, y + h);
        c.drawRoundRect(rect, rx, ry, p);
    }

    private static int alpha(int color, int a) {
        if (a < 0) a = 0;
        if (a > 255) a = 255;
        return (color & 0x00FFFFFF) | (a << 24);
    }

    private void drawEar(Canvas c, Palettes.Pal pal, boolean left, float angle) {
        float pivotX = left ? 88f : 172f;
        float sign = left ? 1f : -1f;

        c.save();
        c.translate(pivotX, 76f);
        c.rotate(angle);
        c.scale(sign, 1f);

        int earColor = left ? pal.earLeft : pal.earRight;
        earPath.reset();
        earPath.moveTo(-6f, -44f);
        earPath.lineTo(-21f, 3f);
        earPath.lineTo(25f, -14f);
        earPath.close();
        c.drawPath(earPath, fill(earColor));
        c.drawPath(earPath, stroke(pal.outline, 2.6f));

        earPath.reset();
        earPath.moveTo(-4f, -29f);
        earPath.lineTo(-10f, -5f);
        earPath.lineTo(15f, -13f);
        earPath.close();
        c.drawPath(earPath, fill(pal.earInner));

        c.restore();
    }

    private void drawEye(Canvas c, Palettes.Pal pal, float cx, float cy, int eyeColor,
                         float happy, float startle, float blink, float pdx, float pdy) {
        int feature = pal.feature;
        int outline = pal.outline;

        if (happy > 0.45f && startle < 0.4f) {
            tmp.reset();
            tmp.moveTo(cx - 13f, cy + 4f);
            tmp.quadTo(cx, cy - 12f, cx + 13f, cy + 4f);
            c.drawPath(tmp, stroke(feature, 3.2f));
            return;
        }

        if (startle > 0.45f) {
            ovalC(c, fill(0xFFFFFDF8), cx, cy, 13.5f, 15.5f);
            ovalC(c, stroke(outline, 2.4f), cx, cy, 13.5f, 15.5f);

            float px = cx + pdx * 0.3f;
            float py = cy + pdy * 0.3f;
            ovalC(c, fill(eyeColor), px, py, 8.5f, 9.5f);
            ovalC(c, fill(0xFF1E1A1E), px, py, 3.6f, 4.2f);
            ovalC(c, fill(alpha(0xFFFFFFFF, 235)), cx - 3.5f, cy - 5.0f, 2.5f, 2.5f);
            return;
        }

        if (blink < 0.18f) {
            tmp.reset();
            tmp.moveTo(cx - 12f, cy);
            tmp.quadTo(cx, cy + 5f, cx + 12f, cy);
            c.drawPath(tmp, stroke(feature, 3.0f));
            return;
        }

        c.save();
        c.translate(cx, cy);
        c.scale(1.0f, Math.max(0.12f, blink));
        ovalC(c, fill(eyeColor), 0f, 0f, 13.0f, 15.0f);
        ovalC(c, stroke(outline, 2.6f), 0f, 0f, 13.0f, 15.0f);

        ovalC(c, fill(0xFF1F1A20), pdx, pdy, 5.4f, 11.2f);
        ovalC(c, fill(alpha(0xFFFFFFFF, 235)), pdx - 3.4f, pdy - 5.2f, 3.0f, 3.0f);
        ovalC(c, fill(alpha(0xFFFFFFFF, 180)), pdx + 3.2f, pdy + 4.2f, 1.6f, 1.6f);
        c.restore();
    }

    /**
     * Рисует котика в логических координатах 260x260 (текущая матрица холста уже
     * задаёт положение и масштаб). Спрайт-флип, сальто и частицы рисует вызывающий код.
     */
    public void drawCat(Canvas c, Palettes.Pal pal,
                        float time, float blink, float happy, float startle,
                        float tailAngle, float earTwitch, float pupilDx, float pupilDy,
                        float squashX, float squashY, float tilt, float air,
                        float headBob, float dangle, boolean drawShadow) {
        int outline = pal.outline;
        int feature = pal.feature;
        int bodyColor = pal.body;
        float d = Math.max(0f, Math.min(1f, dangle));

        c.save();

        // Мягкая тень (на весу её нет)
        if (drawShadow && d < 0.98f) {
            int sh = (int) (46f * (1f - 0.35f * air) * (1f - d));
            oval(c, fill(alpha(0xFF140F19, sh)), 70f, 235f, 120f, 16f);
        }

        c.save();
        // Дыхание / прыжок / приземление — вокруг нижней точки
        c.translate(130f, 236f);
        c.rotate(tilt);
        c.scale(squashX, squashY);
        c.translate(-130f, -236f);

        // --- Хвост ---
        c.save();
        c.translate(170f, 214f);
        c.rotate(tailAngle);
        tailPath.reset();
        tailPath.moveTo(0f, 0f);
        float tipX, tipY;
        if (d > 0.02f) {
            float sway = (float) Math.sin(time * 4.6f) * (2.0f + 3.0f * d);
            tailPath.cubicTo(12.0f, 8.0f, 12.0f + sway, 24.0f, 3.0f + sway * 1.5f, 38.0f + 3.0f * d);
            tipX = 3.0f + sway * 1.5f;
            tipY = 38.0f + 3.0f * d;
        } else {
            tailPath.cubicTo(26f, 6f, 52f, -12f, 46f, -62f);
            tipX = 46f;
            tipY = -62f;
        }
        c.drawPath(tailPath, stroke(outline, 22.0f));
        c.drawPath(tailPath, stroke(pal.tailColor, 17.0f));
        if (pal.tailTip != 0) {
            ovalC(c, fill(pal.tailTip), tipX, tipY, 8.5f, 8.5f);
        }
        c.restore();

        // --- Тело ---
        bodyPath.reset();
        bodyPath.moveTo(130f, 122f);
        bodyPath.cubicTo(168f, 122f, 183f, 152f, 184f, 186f);
        bodyPath.cubicTo(185f, 216f, 165f, 229f, 130f, 229f);
        bodyPath.cubicTo(95f, 229f, 75f, 216f, 76f, 186f);
        bodyPath.cubicTo(77f, 152f, 92f, 122f, 130f, 122f);
        bodyPath.close();

        c.drawPath(bodyPath, fill(bodyColor));
        c.drawPath(bodyPath, stroke(outline, 2.6f));

        if (pal.patches) {
            c.save();
            c.clipPath(bodyPath);
            oval(c, fill(pal.patchLeft), 54f, 168f, 78f, 78f);
            oval(c, fill(pal.patchRight), 146f, 178f, 66f, 72f);
            c.restore();
            c.drawPath(bodyPath, stroke(outline, 2.6f));
        }

        // Светлое брюшко
        oval(c, fill(pal.belly), 103f, 164f, 54f, 56f);

        int pawColor = pal.paw;

        // Задние лапки на весу: свешиваются из-под бёдер
        if (d > 0.02f) {
            float hang = 23.0f * d;
            float[] cxs = {82.0f, 178.0f};
            float[] phases = {0.0f, 1.7f};
            float[] sides = {-1.0f, 1.0f};
            for (int i = 0; i < 2; i++) {
                float swing = (float) Math.sin(time * 6.2f + phases[i]) * 7.0f * d;
                c.save();
                c.translate(cxs[i], 212.0f);
                c.rotate(sides[i] * 5.0f * d + swing);
                float lh = 18.0f + hang;
                roundRect(c, fill(bodyColor), -8.5f, 0f, 17f, lh, 8.5f, 8.5f);
                roundRect(c, stroke(outline, 2.6f), -8.5f, 0f, 17f, lh, 8.5f, 8.5f);
                roundRect(c, fill(pawColor), -6.0f, lh - 11.0f, 12f, 8.5f, 4.2f, 4.2f);
                c.restore();
            }
        }

        // Задние лапки (бёдра)
        oval(c, fill(bodyColor), 64f, 178f, 55f, 52f);
        oval(c, stroke(outline, 2.6f), 64f, 178f, 55f, 52f);
        oval(c, fill(bodyColor), 141f, 178f, 55f, 52f);
        oval(c, stroke(outline, 2.6f), 141f, 178f, 55f, 52f);

        if (d > 0.02f) {
            // Передние лапки на весу: вытянуты вниз и покачиваются
            float hang = 24.0f * d;
            float[] cxs = {108.0f, 152.0f};
            float[] phases = {0.0f, 1.5f};
            float[] sides = {-1.0f, 1.0f};
            for (int i = 0; i < 2; i++) {
                float swing = (float) Math.sin(time * 5.4f + phases[i]) * 6.0f * d;
                c.save();
                c.translate(cxs[i], 208.0f);
                c.rotate(sides[i] * 3.0f * d + swing);
                float lh = 22.0f + hang;
                roundRect(c, fill(bodyColor), -9.5f, 0f, 19f, lh, 9.5f, 9.5f);
                roundRect(c, stroke(outline, 2.6f), -9.5f, 0f, 19f, lh, 9.5f, 9.5f);
                roundRect(c, fill(pawColor), -6.5f, lh - 12.0f, 13f, 9.5f, 4.7f, 4.7f);
                Paint tp = stroke(alpha(feature, 150), 1.5f);
                c.drawLine(-2.4f, lh - 6.2f, -2.4f, lh - 2.0f, tp);
                c.drawLine(2.4f, lh - 6.2f, 2.4f, lh - 2.0f, tp);
                c.restore();
            }
        } else {
            // Обычные передние лапки
            oval(c, fill(pawColor), 93f, 214f, 39f, 24f);
            oval(c, stroke(outline, 2.6f), 93f, 214f, 39f, 24f);
            oval(c, fill(pawColor), 128f, 214f, 39f, 24f);
            oval(c, stroke(outline, 2.6f), 128f, 214f, 39f, 24f);
            Paint lp = stroke(alpha(feature, 150), 1.6f);
            for (int i = 0; i < 4; i++) {
                float x = new float[]{105f, 120f, 140f, 155f}[i];
                c.drawLine(x, 225f, x, 234f, lp);
            }
        }

        // Ошейник
        roundRect(c, fill(pal.collar), 93f, 148f, 74f, 17f, 8.5f, 8.5f);
        roundRect(c, stroke(outline, 2.2f), 93f, 148f, 74f, 17f, 8.5f, 8.5f);

        // --- Голова ---
        c.save();
        c.translate(0f, headBob);

        float flatten = 30.0f * startle;
        drawEar(c, pal, true, -flatten + earTwitch);
        drawEar(c, pal, false, flatten - earTwitch * 0.6f);

        headPath.reset();
        rect.set(69f, 55f, 191f, 160f);
        headPath.addOval(rect, Path.Direction.CW);

        c.drawPath(headPath, fill(bodyColor));
        c.drawPath(headPath, stroke(outline, 2.6f));

        if (pal.mask != 0 || pal.patches) {
            c.save();
            c.clipPath(headPath);
            if (pal.mask != 0) {
                oval(c, fill(pal.mask), 86f, 88f, 88f, 72f);
            }
            if (pal.patches) {
                oval(c, fill(pal.patchLeft), 54f, 48f, 72f, 66f);
                oval(c, fill(pal.patchRight), 164f, 52f, 66f, 76f);
            }
            c.restore();
            c.drawPath(headPath, stroke(outline, 2.6f));
        }

        // Полоски на лбу
        if (pal.striped) {
            Paint sp = stroke(alpha(pal.stripe, 235), 5.2f);
            c.drawLine(130f, 68f, 130f, 86f, sp);
            c.drawLine(114f, 73f, 119f, 88f, sp);
            c.drawLine(146f, 73f, 141f, 88f, sp);
            c.drawLine(77f, 115f, 87f, 117f, sp);
            c.drawLine(183f, 115f, 173f, 117f, sp);
        }

        // Глаза
        drawEye(c, pal, 106f, 112f, pal.eyeLeft, happy, startle, blink, pupilDx, pupilDy);
        drawEye(c, pal, 154f, 112f, pal.eyeRight, happy, startle, blink, pupilDx, pupilDy);

        // Мордочка
        oval(c, fill(pal.belly), 107f, 122f, 46f, 29f);

        // Нос
        tmp.reset();
        tmp.moveTo(124f, 127f);
        tmp.lineTo(136f, 127f);
        tmp.lineTo(130f, 134f);
        tmp.close();
        c.drawPath(tmp, fill(pal.nose));
        c.drawPath(tmp, stroke(feature, 1.7f));

        // Рот
        if (happy > 0.5f && startle < 0.4f) {
            tmp.reset();
            rect.set(120.5f, 134.5f, 139.5f, 148.0f);
            tmp.addOval(rect, Path.Direction.CW);
            c.drawPath(tmp, fill(0xFF7E3140));
            c.drawPath(tmp, stroke(feature, 2.0f));
            c.save();
            c.clipPath(tmp);
            oval(c, fill(0xFFF27C8E), 123.5f, 141.0f, 13f, 9.5f);
            c.restore();
        } else if (startle > 0.45f) {
            ovalC(c, fill(0xFF7E3140), 130f, 142f, 4.8f, 6.5f);
            ovalC(c, stroke(feature, 2.0f), 130f, 142f, 4.8f, 6.5f);
        } else {
            tmp.reset();
            tmp.moveTo(130f, 134f);
            tmp.lineTo(130f, 139f);
            tmp.quadTo(123f, 146f, 116f, 139f);
            tmp.moveTo(130f, 139f);
            tmp.quadTo(137f, 146f, 144f, 139f);
            c.drawPath(tmp, stroke(feature, 2.2f));
        }

        // Румянец
        if (happy > 0.02f) {
            int ba = (int) (120f * Math.min(1f, happy));
            oval(c, fill(alpha(pal.blush, ba)), 82f, 133f, 20f, 10f);
            oval(c, fill(alpha(pal.blush, ba)), 158f, 133f, 20f, 10f);
        }

        // Усы
        Paint wp = stroke(alpha(pal.whisker, 190), 1.5f);
        float[][] wh = {{130f, 123f}, {136f, 136f}, {142f, 150f}};
        for (float[] pair : wh) {
            c.drawLine(92f, pair[0], 59f, pair[1], wp);
            c.drawLine(168f, pair[0], 201f, pair[1], wp);
        }

        c.restore(); // head group

        // Колокольчик
        ovalC(c, fill(pal.bell), 130f, 168f, 8f, 8f);
        ovalC(c, stroke(outline, 2.0f), 130f, 168f, 8f, 8f);
        c.drawLine(122.5f, 168f, 137.5f, 168f, stroke(alpha(feature, 190), 1.5f));
        ovalC(c, fill(alpha(0xFFFFFFFF, 190)), 127.2f, 165.0f, 2.1f, 2.1f);

        c.restore(); // cat transform
        c.restore();
    }
}
