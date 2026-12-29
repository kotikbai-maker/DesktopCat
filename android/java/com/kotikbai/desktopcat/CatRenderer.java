package com.kotikbai.desktopcat;

import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;

/**
 * Порт отрисовки котика из cat_render.py (Qt) на android.graphics.Canvas.
 * Координаты — логические 260x260, как в desktop-версии.
 * Версия 1.4: мягкие градиенты, пушистые щёчки и хвост, живые глаза с бликами,
 * подушечки лапок, блик на колокольчике, наклон головы, «месение» лапок и дрожь мурчания.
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
    private final Path tuftPath = new Path();
    private final Path mouthPath = new Path();

    private static int mix(int a, int b, float k) {
        if (k < 0f) k = 0f;
        if (k > 1f) k = 1f;
        int ar = (a >> 16) & 0xFF, ag = (a >> 8) & 0xFF, ab = a & 0xFF;
        int br = (b >> 16) & 0xFF, bg = (b >> 8) & 0xFF, bb = b & 0xFF;
        int r = (int) (ar + (br - ar) * k);
        int g = (int) (ag + (bg - ag) * k);
        int bl = (int) (ab + (bb - ab) * k);
        return 0xFF000000 | (r << 16) | (g << 8) | bl;
    }

    private static int withAlpha(int color, int a) {
        if (a < 0) a = 0;
        if (a > 255) a = 255;
        return (color & 0x00FFFFFF) | (a << 24);
    }

    private Paint fill(int color) {
        fillPaint.setStyle(Paint.Style.FILL);
        fillPaint.setShader(null);
        fillPaint.setColor(color);
        return fillPaint;
    }

    private Paint fillShader(Shader shader) {
        fillPaint.setStyle(Paint.Style.FILL);
        fillPaint.setShader(shader);
        fillPaint.setColor(0xFFFFFFFF);
        return fillPaint;
    }

    private Paint stroke(int color, float width) {
        strokePaint.setStyle(Paint.Style.STROKE);
        strokePaint.setShader(null);
        strokePaint.setColor(color);
        strokePaint.setStrokeWidth(width);
        strokePaint.setStrokeCap(Paint.Cap.ROUND);
        strokePaint.setStrokeJoin(Paint.Join.ROUND);
        return strokePaint;
    }

    private Paint strokeShader(Shader shader, float width) {
        strokePaint.setStyle(Paint.Style.STROKE);
        strokePaint.setShader(shader);
        strokePaint.setColor(0xFFFFFFFF);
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

    private void arc(Canvas c, Paint p, float x, float y, float w, float h, float start, float sweep) {
        rect.set(x, y, x + w, y + h);
        c.drawArc(rect, start, sweep, false, p);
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
        earPath.quadTo(-15f, -22f, -21f, 3f);
        earPath.quadTo(2f, -3f, 25f, -14f);
        earPath.quadTo(15f, -30f, -6f, -44f);
        earPath.close();

        LinearGradient grad = new LinearGradient(-8f, -44f, -8f, 0f,
                new int[]{mix(earColor, 0xFFFFFFFF, 0.22f), earColor, mix(earColor, pal.outline, 0.14f)},
                new float[]{0f, 0.55f, 1f}, Shader.TileMode.CLAMP);
        c.drawPath(earPath, fillShader(grad));
        c.drawPath(earPath, stroke(pal.outline, 2.7f));

        earPath.reset();
        earPath.moveTo(-4f, -29f);
        earPath.quadTo(-8f, -16f, -10f, -5f);
        earPath.quadTo(3f, -9f, 15f, -13f);
        earPath.quadTo(8f, -22f, -4f, -29f);
        earPath.close();
        c.drawPath(earPath, fill(pal.earInner));

        // Нежная шёрстка у основания уха
        Paint fluff = stroke(withAlpha(pal.belly, 165), 1.4f);
        c.drawLine(-2.5f, -17f, -4.0f, -9f, fluff);
        c.drawLine(1.5f, -19f, 1.0f, -10f, fluff);
        c.drawLine(5.5f, -20f, 6.5f, -12f, fluff);

        // Мягкий блик по внешнему краю
        c.drawLine(-5.5f, -38f, -15f, -8f, stroke(withAlpha(0xFFFFFFFF, 70), 1.3f));

        c.restore();
    }

    private void drawEye(Canvas c, Palettes.Pal pal, float cx, float cy, int eyeColor,
                         float happy, float startle, float blink, float pdx, float pdy,
                         float mirror) {
        int feature = pal.feature;
        int outline = pal.outline;

        if (happy > 0.45f && startle < 0.4f) {
            // Довольный прищур: дуга с ресничкой
            tmp.reset();
            tmp.moveTo(cx - 13.5f, cy + 4.5f);
            tmp.quadTo(cx, cy - 13.0f, cx + 13.5f, cy + 4.5f);
            c.drawPath(tmp, stroke(feature, 3.3f));
            c.drawLine(cx + mirror * 13.5f, cy + 4.5f, cx + mirror * 17.5f, cy + 1.0f,
                    stroke(withAlpha(feature, 210), 2.0f));
            return;
        }

        if (startle > 0.45f) {
            // Широко раскрытые от испуга глаза: белок, радужка, крошечный зрачок
            float k = Math.max(0f, Math.min(1f, (startle - 0.45f) / 0.55f));
            float rx = 13.5f + 1.2f * k;
            float ry = 15.5f + 1.6f * k;
            ovalC(c, fill(0xFFFFFDF8), cx, cy, rx, ry);
            ovalC(c, stroke(outline, 2.4f), cx, cy, rx, ry);

            float px = cx + pdx * 0.30f;
            float py = cy + pdy * 0.30f;
            RadialGradient iris = new RadialGradient(px - 1.5f, py - 2.0f, 11.0f,
                    new int[]{mix(eyeColor, 0xFFFFFFFF, 0.30f), eyeColor, mix(eyeColor, 0xFF000000, 0.35f)},
                    new float[]{0f, 0.7f, 1f}, Shader.TileMode.CLAMP);
            ovalC(c, fillShader(iris), px, py, 8.5f, 9.5f);

            ovalC(c, fill(0xFF1E1A1E), px, py, 3.2f, 3.8f);
            ovalC(c, fill(withAlpha(0xFFFFFFFF, 240)), cx - 4.0f, cy - 5.5f, 2.6f, 2.6f);
            ovalC(c, fill(withAlpha(0xFFFFFFFF, 150)), cx + 4.2f, cy + 5.0f, 1.2f, 1.2f);
            return;
        }

        if (blink < 0.18f) {
            // Закрытый глаз: мягкая дуга
            tmp.reset();
            tmp.moveTo(cx - 12.0f, cy + 0.5f);
            tmp.quadTo(cx, cy + 5.8f, cx + 12.0f, cy + 0.5f);
            c.drawPath(tmp, stroke(feature, 3.0f));
            return;
        }

        c.save();
        c.translate(cx, cy);
        c.scale(1.0f, Math.max(0.12f, blink));

        ovalC(c, fill(0xFFFFFDF8), 0f, 0f, 13.6f, 15.6f);
        ovalC(c, stroke(outline, 2.6f), 0f, 0f, 13.6f, 15.6f);

        RadialGradient iris = new RadialGradient(-2.5f, -3.0f, 16.5f,
                new int[]{mix(eyeColor, 0xFFFFFFFF, 0.42f), eyeColor, mix(eyeColor, 0xFF000000, 0.30f)},
                new float[]{0f, 0.55f, 1f}, Shader.TileMode.CLAMP);
        ovalC(c, fillShader(iris), 0f, 0f, 11.6f, 13.6f);

        // Верхнее веко — мягкая полутень
        tmp.reset();
        tmp.moveTo(-12.5f, -6.0f);
        tmp.quadTo(0.0f, -17.5f, 12.5f, -6.0f);
        tmp.quadTo(0.0f, -12.5f, -12.5f, -6.0f);
        tmp.close();
        c.drawPath(tmp, fill(withAlpha(outline, 70)));

        // Зрачок (вытянутый) и ободок радужки
        ovalC(c, fill(0xFF1F1A20), pdx, pdy, 5.4f, 11.2f);
        ovalC(c, stroke(withAlpha(0xFF1F1A20, 110), 1.0f), pdx, pdy, 6.4f, 12.2f);

        // Блики: крупный сверху, маленький снизу и искорка
        ovalC(c, fill(withAlpha(0xFFFFFFFF, 238)), pdx - 3.6f, pdy - 5.6f, 3.2f, 3.2f);
        ovalC(c, fill(withAlpha(0xFFFFFFFF, 190)), pdx + 3.4f, pdy + 4.6f, 1.7f, 1.7f);
        ovalC(c, fill(withAlpha(0xFFFFFFFF, 210)), pdx - 5.8f, pdy + 1.6f, 1.0f, 1.0f);

        c.restore();
    }

    private final Paint arcPaint = new Paint(Paint.ANTI_ALIAS_FLAG);

    private RectF rectOf(float x, float y, float w, float h) {
        rect.set(x, y, x + w, y + h);
        return rect;
    }

    private Paint stripePaint(int color) {
        arcPaint.setStyle(Paint.Style.STROKE);
        arcPaint.setColor(withAlpha(color, 170));
        arcPaint.setStrokeWidth(4.6f);
        arcPaint.setStrokeCap(Paint.Cap.ROUND);
        return arcPaint;
    }

    /**
     * Рисует котика в логических координатах 260x260 (текущая матрица холста уже
     * задаёт положение и масштаб). Спрайт-флип, сальто и частицы рисует вызывающий код.
     */
    public void drawCat(Canvas c, Palettes.Pal pal,
                        float time, float blink, float happy, float startle,
                        float tailAngle, float earTwitch, float earTwitchLeft, float earTwitchRight,
                        float pupilDx, float pupilDy, float squashX, float squashY,
                        float tilt, float air, float headBob, float dangle, boolean drawShadow,
                        float headTilt, float whiskerSway, float pawKnead, float purr) {
        int outline = pal.outline;
        int feature = pal.feature;
        int bodyColor = pal.body;
        float d = Math.max(0f, Math.min(1f, dangle));
        float h = Math.max(0f, Math.min(1f, happy));
        float pr = Math.max(0f, Math.min(1f, purr));

        c.save();

        // Мягкая многослойная тень под котом (на весу тени нет)
        if (drawShadow && d < 0.98f) {
            int baseA = (int) (46f * (1f - 0.35f * air) * (1f - d));
            oval(c, fill(withAlpha(0xFF140F19, (int) (baseA * 0.35f))), 56f, 229f, 148f, 26f);
            oval(c, fill(withAlpha(0xFF140F19, (int) (baseA * 0.55f))), 64f, 232f, 132f, 20f);
            oval(c, fill(withAlpha(0xFF140F19, baseA)), 72f, 235f, 116f, 15f);
        }

        c.save();
        // Дыхание / прыжок / приземление — вокруг нижней точки
        c.translate(130f, 236f);
        c.rotate(tilt);
        c.scale(squashX, squashY);
        c.translate(-130f, -236f);

        // Лёгкая дрожь мурчания
        if (pr > 0.01f) {
            float ph = time * 25f * 6.2831853f * 0.2f;
            c.translate((float) Math.sin(ph) * 0.65f * pr,
                    (float) Math.cos(ph + 0.7f) * 0.45f * pr);
        }

        // --- Хвост ---
        int tailColor = pal.tailColor != 0 ? pal.tailColor : bodyColor;
        c.save();
        c.translate(170f, 214f);
        c.rotate(tailAngle);
        tailPath.reset();
        tailPath.moveTo(0f, 0f);
        float tipX, tipY, tipAngle;
        float gx0, gy0, gx1, gy1;
        float sway = (float) Math.sin(time * 4.6f) * (2.0f + 3.0f * d);
        if (d > 0.02f) {
            tailPath.cubicTo(12.0f, 8.0f, 12.0f + sway, 24.0f, 3.0f + sway * 1.5f, 38.0f + 3.0f * d);
            tipX = 3.0f + sway * 1.5f;
            tipY = 38.0f + 3.0f * d;
            tipAngle = 4.0f;
            gx0 = 10.0f; gy0 = 0.0f; gx1 = 3.0f; gy1 = 40.0f;
        } else {
            tailPath.cubicTo(26f, 6f, 52f, -12f, 46f, -62f);
            tipX = 46f;
            tipY = -62f;
            tipAngle = -10.0f;
            gx0 = 12.0f; gy0 = 0.0f; gx1 = 50.0f; gy1 = -62.0f;
        }

        c.drawPath(tailPath, stroke(outline, 22.4f));
        LinearGradient tgrad = new LinearGradient(gx0, gy0, gx1, gy1,
                new int[]{tailColor, mix(tailColor, 0xFFFFFFFF, 0.06f), mix(tailColor, 0xFFFFFFFF, 0.16f)},
                new float[]{0f, 0.6f, 1f}, Shader.TileMode.CLAMP);
        c.drawPath(tailPath, strokeShader(tgrad, 17.0f));

        // Мягкий блик вдоль хвоста
        tmp.reset();
        if (d > 0.02f) {
            tmp.moveTo(4.0f, 10.0f);
            tmp.quadTo(7.0f, 22.0f, 4.0f + sway, 32.0f);
        } else {
            tmp.moveTo(10.0f, 2.0f);
            tmp.cubicTo(28.0f, 7.0f, 43.0f, -8.0f, 43.0f, -32.0f);
        }
        c.drawPath(tmp, stroke(withAlpha(0xFFFFFFFF, 55), 2.2f));

        if (pal.tailTip != 0) {
            c.save();
            c.translate(tipX, tipY);
            c.rotate(tipAngle);
            ovalC(c, fill(pal.tailTip), 0f, 0f, 8.8f, 8.8f);
            ovalC(c, fill(withAlpha(0xFFFFFFFF, 45)), -2.6f, -2.8f, 3.0f, 2.4f);
            c.restore();
        } else {
            Paint fluff = stroke(tailColor, 3.0f);
            if (d > 0.02f) {
                c.drawLine(tipX - 3.0f, tipY + 6.0f, tipX - 5.0f, tipY + 10.0f, fluff);
                c.drawLine(tipX + 1.0f, tipY + 7.0f, tipX + 1.5f, tipY + 11.0f, fluff);
            } else {
                c.drawLine(tipX - 5.0f, tipY + 2.0f, tipX - 7.0f, tipY - 4.0f, fluff);
                c.drawLine(tipX + 3.0f, tipY - 4.0f, tipX + 3.0f, tipY - 9.0f, fluff);
            }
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

        LinearGradient bodyFill = new LinearGradient(85f, 122f, 180f, 230f,
                new int[]{mix(bodyColor, 0xFFFFFFFF, 0.18f), bodyColor, mix(bodyColor, outline, 0.10f)},
                new float[]{0f, 0.45f, 1f}, Shader.TileMode.CLAMP);
        c.drawPath(bodyPath, fillShader(bodyFill));
        c.drawPath(bodyPath, stroke(outline, 2.6f));

        c.save();
        c.clipPath(bodyPath);
        if (pal.patches) {
            oval(c, fill(pal.patchLeft), 54f, 168f, 78f, 78f);
            oval(c, fill(pal.patchRight), 146f, 178f, 66f, 72f);
            oval(c, fill(withAlpha(0xFF140C14, 30)), 62f, 206f, 136f, 40f);
        } else {
            oval(c, fill(withAlpha(0xFF140C14, 26)), 58f, 204f, 144f, 46f);
        }
        c.restore();

        if (pal.patches) {
            c.drawPath(bodyPath, stroke(outline, 2.6f));
        }

        // Полоски на боках
        if (pal.striped) {
            c.save();
            c.clipPath(bodyPath);
            Paint sp = stripePaint(pal.stripe);
            c.drawArc(rectOf(70f, 150f, 34f, 30f), 150f, 70f, false, sp);
            c.drawArc(rectOf(156f, 152f, 34f, 30f), -40f, 70f, false, sp);
            c.drawArc(rectOf(66f, 176f, 34f, 30f), 150f, 60f, false, sp);
            c.drawArc(rectOf(160f, 178f, 34f, 30f), -30f, 60f, false, sp);
            c.restore();
        }

        // Светлое брюшко с градиентом и пушинкой
        RadialGradient bellyFill = new RadialGradient(128f, 182f, 36f,
                new int[]{mix(pal.belly, 0xFFFFFFFF, 0.35f), pal.belly},
                new float[]{0f, 1f}, Shader.TileMode.CLAMP);
        oval(c, fillShader(bellyFill), 103f, 164f, 54f, 56f);
        Paint bellyFluff = stroke(withAlpha(pal.belly, 150), 1.6f);
        c.drawArc(rectOf(112f, 178f, 14f, 14f), 20f, 110f, false, bellyFluff);
        c.drawArc(rectOf(124f, 182f, 14f, 14f), 50f, 110f, false, bellyFluff);
        c.drawArc(rectOf(136f, 178f, 14f, 14f), 50f, 110f, false, bellyFluff);

        int pawColor = pal.paw != 0 ? pal.paw : bodyColor;

        // Задние лапки на весу: свешиваются из-под бёдер и болтают лапками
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
                roundRect(c, fill(mix(bodyColor, 0xFFFFFFFF, 0.08f)), -8.5f, 0f, 17f, lh, 8.5f, 8.5f);
                roundRect(c, stroke(outline, 2.6f), -8.5f, 0f, 17f, lh, 8.5f, 8.5f);
                roundRect(c, fill(pawColor), -6.0f, lh - 11.0f, 12f, 8.5f, 4.2f, 4.2f);
                c.restore();
            }
        }

        // Задние лапки (бёдра) с объёмным градиентом
        float[] thighX = {64f, 141f};
        for (float tx : thighX) {
            float ccx = tx + 27.5f;
            float ccy = 178f + 26f;
            RadialGradient g = new RadialGradient(ccx - 8f, ccy - 10f, 40f,
                    new int[]{mix(bodyColor, 0xFFFFFFFF, 0.18f), bodyColor},
                    new float[]{0f, 1f}, Shader.TileMode.CLAMP);
            oval(c, fillShader(g), tx, 178f, 55f, 52f);
            oval(c, stroke(outline, 2.6f), tx, 178f, 55f, 52f);
        }

        // Передние лапки
        if (d > 0.02f) {
            // На весу: вытянуты вниз, покачиваются, видны розовые подушечки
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
                roundRect(c, fill(mix(bodyColor, 0xFFFFFFFF, 0.08f)), -9.5f, 0f, 19f, lh, 9.5f, 9.5f);
                roundRect(c, stroke(outline, 2.6f), -9.5f, 0f, 19f, lh, 9.5f, 9.5f);
                roundRect(c, fill(pawColor), -6.5f, lh - 12.0f, 13f, 9.5f, 4.7f, 4.7f);
                int pad = mix(pal.blush, 0xFFFF9DB1, 0.5f);
                ovalC(c, fill(pad), 0.0f, lh - 5.2f, 3.4f, 2.4f);
                ovalC(c, fill(pad), -3.6f, lh - 9.0f, 1.4f, 1.5f);
                ovalC(c, fill(pad), 0.0f, lh - 10.0f, 1.4f, 1.5f);
                ovalC(c, fill(pad), 3.6f, lh - 9.0f, 1.4f, 1.5f);
                c.restore();
            }
        } else {
            // Обычные передние лапки; при глажке «месят» по очереди
            float[] px = {93f, 128f};
            for (int i = 0; i < 2; i++) {
                float lift = 0f;
                if (pawKnead > 0.01f) {
                    float ph = time * 5.2f + (i == 1 ? (float) Math.PI : 0f);
                    lift = Math.max(0f, (float) Math.sin(ph)) * 2.2f * pawKnead;
                }
                float py = 214f - lift;
                LinearGradient g = new LinearGradient(px[i], py, px[i], py + 24f,
                        new int[]{mix(pawColor, 0xFFFFFFFF, 0.16f), pawColor},
                        new float[]{0f, 1f}, Shader.TileMode.CLAMP);
                oval(c, fillShader(g), px[i], py, 39f, 24f);
                oval(c, stroke(outline, 2.6f), px[i], py, 39f, 24f);
            }
            Paint toe = stroke(withAlpha(feature, 150), 1.6f);
            float[] toeX = {105f, 120f, 140f, 155f};
            for (float tx : toeX) {
                c.drawLine(tx, 225f, tx, 234f, toe);
            }
            Paint hi = stroke(withAlpha(0xFFFFFFFF, 70), 1.6f);
            c.drawArc(rectOf(100f, 218f, 20f, 14f), 30f, 100f, false, hi);
            c.drawArc(rectOf(136f, 218f, 20f, 14f), 30f, 100f, false, hi);
        }

        // Ошейник (лента) с бликом и градиентом
        LinearGradient cg = new LinearGradient(0f, 148f, 0f, 165f,
                new int[]{mix(pal.collar, 0xFFFFFFFF, 0.22f), pal.collar, mix(pal.collar, 0xFF000000, 0.18f)},
                new float[]{0f, 0.5f, 1f}, Shader.TileMode.CLAMP);
        roundRect(c, fillShader(cg), 93f, 148f, 74f, 17f, 8.5f, 8.5f);
        roundRect(c, stroke(outline, 2.2f), 93f, 148f, 74f, 17f, 8.5f, 8.5f);
        c.drawLine(102f, 152.5f, 158f, 152.5f, stroke(withAlpha(0xFFFFFFFF, 60), 1.2f));

        // --- Голова ---
        c.save();
        c.translate(0f, headBob);
        if (Math.abs(headTilt) > 0.01f) {
            c.rotate(headTilt, 130f, 152f);
        }
        if (pr > 0.01f) {
            c.translate(0f, (float) Math.sin(time * 5.0f * 6.2831853f * 0.2f) * 0.5f * pr);
        }

        float flatten = 30.0f * startle;
        drawEar(c, pal, true, -flatten + earTwitch + earTwitchLeft);
        drawEar(c, pal, false, flatten - earTwitch * 0.6f + earTwitchRight);

        headPath.reset();
        rect.set(69f, 55f, 191f, 160f);
        headPath.addOval(rect, Path.Direction.CW);

        RadialGradient headFill = new RadialGradient(108f, 82f, 92f,
                new int[]{mix(bodyColor, 0xFFFFFFFF, 0.24f), bodyColor, mix(bodyColor, outline, 0.10f)},
                new float[]{0f, 0.55f, 1f}, Shader.TileMode.CLAMP);
        c.drawPath(headPath, fillShader(headFill));
        c.drawPath(headPath, stroke(outline, 2.6f));

        if (pal.mask != 0 || pal.patches) {
            c.save();
            c.clipPath(headPath);
            if (pal.mask != 0) {
                RadialGradient mg = new RadialGradient(130f, 124f, 46f,
                        new int[]{mix(pal.mask, 0xFF000000, 0.10f), pal.mask},
                        new float[]{0f, 1f}, Shader.TileMode.CLAMP);
                oval(c, fillShader(mg), 86f, 88f, 88f, 72f);
            }
            if (pal.patches) {
                oval(c, fill(pal.patchLeft), 54f, 48f, 72f, 66f);
                oval(c, fill(pal.patchRight), 164f, 52f, 66f, 76f);
            }
            // Мягкая тень под подбородком
            oval(c, fill(withAlpha(0xFF140C14, 26)), 80f, 140f, 100f, 28f);
            c.restore();
            c.drawPath(headPath, stroke(outline, 2.6f));
        }

        // Полоски на лбу — мягкие, с закруглениями
        if (pal.striped) {
            Paint sp = stroke(withAlpha(pal.stripe, 225), 5.0f);
            c.drawLine(130f, 67f, 130f, 85f, sp);
            c.drawLine(114f, 72f, 119f, 87f, sp);
            c.drawLine(146f, 72f, 141f, 87f, sp);
            c.drawLine(77f, 114f, 87f, 116f, sp);
            c.drawLine(183f, 114f, 173f, 116f, sp);
        }

        // Пушистые щёчки (мех по бокам головы)
        float[][] tufts = {{-4f, 7f}, {3f, 9.5f}, {10f, 7f}};
        for (int s = -1; s <= 1; s += 2) {
            float side = s;
            float cx0 = 130.0f + side * 57.0f;
            for (float[] td : tufts) {
                float dy = td[0];
                float dx = td[1];
                float by = 122.0f + dy;
                tuftPath.reset();
                tuftPath.moveTo(cx0, by);
                tuftPath.quadTo(cx0 + side * dx * 0.6f, by + 1.5f, cx0 + side * dx, by + 5.5f);
                tuftPath.quadTo(cx0 + side * dx * 0.45f, by + 5.5f, cx0, by + 8.5f);
                tuftPath.close();
                c.drawPath(tuftPath, fill(bodyColor));
                c.drawPath(tuftPath, stroke(outline, 2.0f));
            }
        }

        // Глаза
        drawEye(c, pal, 106f, 112f, pal.eyeLeft, happy, startle, blink, pupilDx, pupilDy, -1.0f);
        drawEye(c, pal, 154f, 112f, pal.eyeRight, happy, startle, blink, pupilDx, pupilDy, 1.0f);

        // Мордочка (мягкий объём)
        RadialGradient muzzle = new RadialGradient(126f, 132f, 30f,
                new int[]{mix(pal.belly, 0xFFFFFFFF, 0.25f), pal.belly},
                new float[]{0f, 1f}, Shader.TileMode.CLAMP);
        oval(c, fillShader(muzzle), 107f, 121f, 46f, 30f);

        // Нос с градиентом и бликом
        tmp.reset();
        tmp.moveTo(123.5f, 127f);
        tmp.quadTo(130f, 125.8f, 136.5f, 127f);
        tmp.lineTo(130f, 134f);
        tmp.close();
        LinearGradient ng = new LinearGradient(0f, 126f, 0f, 134f,
                new int[]{mix(pal.nose, 0xFFFFFFFF, 0.35f), pal.nose},
                new float[]{0f, 1f}, Shader.TileMode.CLAMP);
        c.drawPath(tmp, fillShader(ng));
        c.drawPath(tmp, stroke(feature, 1.6f));
        ovalC(c, fill(withAlpha(0xFFFFFFFF, 120)), 127.4f, 128.6f, 1.5f, 1.0f);

        // Рот
        if (happy > 0.5f && startle < 0.4f) {
            mouthPath.reset();
            rect.set(120.5f, 134.5f, 139.5f, 148.0f);
            mouthPath.addOval(rect, Path.Direction.CW);
            c.drawPath(mouthPath, fill(0xFF7E3140));
            c.drawPath(mouthPath, stroke(feature, 2.0f));
            c.save();
            c.clipPath(mouthPath);
            LinearGradient tongue = new LinearGradient(0f, 140f, 0f, 149f,
                    new int[]{0xFFF27C8E, 0xFFFFA3B5}, null, Shader.TileMode.CLAMP);
            oval(c, fillShader(tongue), 123.5f, 141.0f, 13f, 9.5f);
            c.restore();
            // Крошечные клыки
            Paint fang = fill(withAlpha(0xFFFFFFFF, 235));
            tmp.reset();
            tmp.moveTo(124.5f, 136.0f);
            tmp.lineTo(127.2f, 136.0f);
            tmp.lineTo(125.8f, 139.2f);
            tmp.close();
            c.drawPath(tmp, fang);
            tmp.reset();
            tmp.moveTo(132.8f, 136.0f);
            tmp.lineTo(135.5f, 136.0f);
            tmp.lineTo(134.2f, 139.2f);
            tmp.close();
            c.drawPath(tmp, fang);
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
            if (happy > 0.2f) {
                oval(c, fill(withAlpha(0xFFFF9AAF, (int) (160f * Math.min(1f, happy)))), 126.5f, 141.2f, 7f, 4.2f);
            }
        }

        // Румянец с мягким свечением
        if (happy > 0.02f) {
            int ba = (int) (130f * Math.min(1f, happy));
            float[] blushX = {82f, 158f};
            for (float rx : blushX) {
                RadialGradient blush = new RadialGradient(rx + 10f, 138f, 13f,
                        new int[]{withAlpha(pal.blush, ba), withAlpha(pal.blush, 0)},
                        new float[]{0f, 1f}, Shader.TileMode.CLAMP);
                oval(c, fillShader(blush), rx - 3f, 131f, 26f, 15f);
            }
        }

        // Усы: плавно колышутся и чуть приподнимаются от удовольствия
        int whisker = pal.whisker != 0 ? pal.whisker : feature;
        float swayW = whiskerSway + pr * (float) Math.sin(time * 9.0f) * 1.5f;
        float lift = -1.6f * h;
        Paint wp = stroke(withAlpha(whisker, 190), 1.5f);
        float[][] wh = {{130f, 123f}, {136f, 136f}, {142f, 150f}};
        for (int i = 0; i < 3; i++) {
            float y1 = wh[i][0];
            float y2 = wh[i][1];
            float dy = (i - 1) * swayW;
            c.drawLine(92f, y1 + lift, 59f - Math.abs(swayW) * 0.4f, y2 + dy + lift, wp);
            c.drawLine(168f, y1 + lift, 201f + Math.abs(swayW) * 0.4f, y2 + dy + lift, wp);
        }
        // Точки у основания усов
        Paint dot = fill(withAlpha(whisker, 90));
        float[] dotY = {130f, 136f, 142f};
        for (float wy : dotY) {
            ovalC(c, dot, 92.5f, wy + lift, 1.0f, 1.0f);
            ovalC(c, dot, 167.5f, wy + lift, 1.0f, 1.0f);
        }

        c.restore(); // head group

        // Колокольчик на ошейнике с объёмом и бликом
        RadialGradient bell = new RadialGradient(127.0f, 164.5f, 12.0f,
                new int[]{mix(pal.bell, 0xFFFFFFFF, 0.55f), pal.bell, mix(pal.bell, outline, 0.35f)},
                new float[]{0f, 0.55f, 1f}, Shader.TileMode.CLAMP);
        ovalC(c, fillShader(bell), 130f, 168f, 8.0f, 8.0f);
        ovalC(c, stroke(outline, 2.0f), 130f, 168f, 8.0f, 8.0f);
        c.drawLine(122.5f, 168f, 137.5f, 168f, stroke(withAlpha(feature, 190), 1.5f));
        ovalC(c, fill(withAlpha(0xFFFFFFFF, 225)), 127.2f, 164.8f, 2.2f, 2.2f);
        // Крошечная искорка на колокольчике
        float tw = 0.5f + 0.5f * (float) Math.sin(time * 3.1f);
        ovalC(c, fill(withAlpha(0xFFFFFFFF, (int) (90f + 120f * tw))), 133.6f, 165.4f, 1.0f, 1.0f);

        c.restore(); // cat transform
        c.restore();
    }
}
