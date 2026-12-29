package com.kotikbai.desktopcat;

import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Shader;
import android.view.MotionEvent;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Полноэкранный котик для планшета: глажка пальцем, тап — прыжок,
 * переноска — испуганная мордочка и свешенные лапки, сальто при отпускании.
 */
public final class CatView extends View {

    private static final float CAT = 260f;
    private static final float PICKUP_UP = 14f;       // логические px
    private static final float FLIP_MIN_HEIGHT = 40f; // логические px над полом
    private static final float SLIP_SPEED = 4200f;    // логических px/с (резкий рывок)

    private final SoundBank sound;
    private final SharedPreferences prefs;
    private final CatRenderer renderer = new CatRenderer();
    private final Random rnd = new Random();
    private final float density;

    private Palettes.Pal pal;
    private boolean soundEnabled;

    // Положение и масштаб в экранных px
    private float scale = 2f;
    private float catX = 0f;
    private float catY = 0f;
    private float floorY = 0f;
    private boolean placed = false;

    // Время
    private float t = 0f;
    private long lastNanos = 0L;
    private boolean running = false;
    private boolean attached = false;

    // Эмоции
    private float happy = 0f;
    private float startle = 0f;
    private boolean petting = false;
    private float happyUntil = 0f;
    private float tailAngle = 0f;
    private float nextBlink = 1.8f;
    private float blinkStart = -10f;
    private int blinkQueue = 0;
    private float nextTwitchL = 2.2f;
    private float twitchLStart = -10f;
    private float nextTwitchR = 3.8f;
    private float twitchRStart = -10f;
    private float headTilt = 0f;
    private float purr = 0f;
    private float nextIdleSparkle = 2.4f;
    private float landedAt = -10f;

    // Нажатие/глажка/клик
    private boolean pressed = false;
    private boolean pressOnCat = false;
    private float pressSx = 0f, pressSy = 0f;
    private float pressLx = 0f, pressLy = 0f;
    private float lastSx = 0f, lastSy = 0f;
    private float lastPetLx = 130f, lastPetLy = 140f;
    private float pressTime = 0f;
    private float movedDist = 0f;
    private boolean petActivated = false;
    private float lastTouchTime = -100f;

    // Прыжок
    private boolean jumpActive = false;
    private float jumpSx, jumpSy, jumpTx, jumpTy, jumpT, jumpDur, jumpHeight;
    private int jumpDir = 1;
    private float jumpProgress = 0f;

    // Переноска/сальто
    private boolean dragging = false;
    private float dragGrabDx = 0f, dragGrabDy = 0f;
    private float dragStartedAt = 0f;
    private final List<float[]> dragSamples = new ArrayList<>();
    private float dragSpeed = 0f;
    private float dragVx = 0f;
    private float dangle = 0f;
    private boolean flipActive = false;
    private float flipSx, flipSy, flipTx, flipTy, flipT, flipDur, flipSpin;
    private float flipProgress = 0f;
    private float flipAngle = 0f;

    // Частицы (логические координаты кота)
    private static final class Heart {
        float x, y, vx, vy, size, phase, age, life;
        int color;
    }
    private static final class Puff {
        float x, y, vx, vy, r, age, life;
    }
    private static final class Sparkle {
        float x, y, vx, vy, size, phase, age, life;
        int color;
    }
    private final List<Heart> hearts = new ArrayList<>();
    private final List<Puff> puffs = new ArrayList<>();
    private final List<Sparkle> sparkles = new ArrayList<>();
    private float heartAccum = 0f;

    // Танец под музыку (состояние приходит из MusicService через BeatBus)
    private static final class Note {
        float x, y, vx, vy, size, phase, age, life;
        int kind; // 1 — восьмая, 2 — две связанные
        int color;
    }
    private final List<Note> notes = new ArrayList<>();
    private boolean danceWanted = false;
    private float dance = 0f;
    private float dancePulse = 0f;
    private float dancePhase = 0f;
    private int seenBeatId = 0;
    private float lastNoteAt = -10f;
    private CheckBox danceBox = null;
    private final Path notePath = new Path();

    // UI
    private float gearX, gearY, gearR;
    private boolean gearPressed = false;
    private final Paint uiPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint textPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint bgPaint = new Paint();
    private final Path heartPath = new Path();
    private final Path fxPath = new Path();
    private final RectF fxRect = new RectF();

    public CatView(Context ctx, SoundBank sound, SharedPreferences prefs) {
        super(ctx);
        this.sound = sound;
        this.prefs = prefs;
        this.density = ctx.getResources().getDisplayMetrics().density;
        this.pal = Palettes.byId(prefs.getString("palette", "ginger"));
        this.soundEnabled = prefs.getBoolean("sound", true);
        this.danceWanted = prefs.getBoolean("dance", false);
        this.sound.setEnabled(soundEnabled);
        setFocusable(true);
        setKeepScreenOn(true);
    }

    /** Включён ли танец под музыку (по желанию пользователя). */
    public void setDanceWanted(boolean wanted) {
        danceWanted = wanted;
        prefs.edit().putBoolean("dance", wanted).apply();
        if (!wanted) {
            dance = 0f;
            dancePulse = 0f;
            notes.clear();
        }
        CheckBox box = danceBox;
        if (box != null && box.isChecked() != wanted) {
            box.setChecked(wanted);
        }
        invalidate();
    }

    public boolean isDanceWanted() {
        return danceWanted;
    }

    // ------------------------------------------------------------ lifecycle
    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        attached = true;
        startLoop();
    }

    @Override
    protected void onDetachedFromWindow() {
        attached = false;
        running = false;
        sound.stopPurr();
        removeCallbacks(frame);
        super.onDetachedFromWindow();
    }

    public void onActivityPause() {
        running = false;
        removeCallbacks(frame);
        if (petting) {
            petting = false;
            sound.stopPurr();
            happyUntil = t + 0.45f;
        }
        sound.onPause();
    }

    public void onActivityResume() {
        sound.onResume();
        lastNanos = 0L;
        if (attached) startLoop();
    }

    public void onActivityDestroy() {
        attached = false;
        running = false;
        removeCallbacks(frame);
        sound.release();
    }

    private void startLoop() {
        if (running) return;
        running = true;
        lastNanos = 0L;
        removeCallbacks(frame);
        postOnAnimation(frame);
    }

    private final Runnable frame = new Runnable() {
        @Override
        public void run() {
            if (!running || !attached) return;
            long now = System.nanoTime();
            float dt = lastNanos == 0L ? 0.016f : (now - lastNanos) / 1e9f;
            lastNanos = now;
            if (dt > 0.08f) dt = 0.08f;
            if (dt < 0f) dt = 0f;
            tick(dt);
            invalidate();
            postOnAnimation(this);
        }
    };

    // --------------------------------------------------------------- layout
    @Override
    protected void onSizeChanged(int w, int h, int oldw, int oldh) {
        super.onSizeChanged(w, h, oldw, oldh);
        if (w <= 0 || h <= 0) return;
        float newScale = Math.min(w, h) * 0.45f / CAT;
        newScale = Math.max(1.0f, Math.min(4.0f, newScale));
        float newFloor = h - 18f * density - CAT * newScale;
        if (!placed || oldw <= 0 || oldh <= 0) {
            scale = newScale;
            floorY = newFloor;
            catX = Math.max(0f, w - CAT * scale - 28f * density);
            catY = floorY;
            placed = true;
        } else {
            float relX = w > 0 ? catX / oldw : 0.5f;
            float aboveLogical = (floorY - catY) / scale;
            scale = newScale;
            floorY = newFloor;
            catX = relX * w;
            // Незавершённый полёт/прыжок при повороте экрана аккуратно завершаем
            if (flipActive || jumpActive) {
                flipActive = false;
                jumpActive = false;
                aboveLogical = 0f;
                landedAt = t;
                spawnLandingPuffs();
            }
            catY = floorY - aboveLogical * scale;
            clampCat();
        }
        gearR = 21f * density;
        gearX = w - 26f * density;
        gearY = 26f * density;
        bgPaint.setShader(new LinearGradient(0f, 0f, 0f, h,
                new int[]{0xFFFFF4F8, 0xFFFFE3EF}, null, Shader.TileMode.CLAMP));
    }

    private void clampCat() {
        float maxX = Math.max(0f, getWidth() - CAT * scale);
        if (catX < 0f) catX = 0f;
        if (catX > maxX) catX = maxX;
        if (catY < 0f) catY = 0f;
        if (catY > floorY) catY = floorY;
    }

    // ---------------------------------------------------------------- tick
    private void tick(float dt) {
        t += dt;

        if (jumpActive) {
            jumpT += dt / jumpDur;
            float p = Math.min(1f, jumpT);
            jumpProgress = p;
            catX = jumpSx + (jumpTx - jumpSx) * p;
            catY = jumpSy - jumpHeight * 4f * p * (1f - p);
            if (jumpT >= 1f) {
                catX = jumpTx;
                catY = jumpTy;
                jumpActive = false;
                jumpProgress = 0f;
                landedAt = t;
                spawnLandingPuffs();
                spawnSparkles(5, null, 212f, 52f);
            }
        }

        if (flipActive) {
            flipT += dt / flipDur;
            float p = Math.min(1f, flipT);
            flipProgress = p;
            flipAngle = flipSpin * p;
            catX = flipSx + (flipTx - flipSx) * p;
            catY = flipSy + (flipTy - flipSy) * (float) Math.pow(p, 1.65);
            if (flipT >= 1f) {
                catX = flipTx;
                catY = flipTy;
                flipActive = false;
                flipProgress = 0f;
                flipAngle = 0f;
                landedAt = t;
                spawnLandingPuffs();
                spawnSparkles(6, null, 212f, 54f);
            }
        }

        float targetDangle = dragging ? 1f : 0f;
        dangle += (targetDangle - dangle) * Math.min(1f, dt * 14f);
        if (!dragging && dangle < 0.01f) dangle = 0f;

        // Танец под музыку: читаем снимок детектора бита
        boolean busy = jumpActive || flipActive || dragging;
        boolean musicActive = false;
        double beatBpm = 0.0;
        if (danceWanted) {
            int bid = BeatBus.beatId;
            double lastBeat = BeatBus.lastBeat;
            double nowSec = System.nanoTime() / 1e9;
            if (bid != seenBeatId && bid > 0) {
                seenBeatId = bid;
                if (nowSec - lastBeat < 0.6) {
                    dancePulse = Math.max(dancePulse,
                            0.55f + 0.45f * (float) Math.max(0.0, Math.min(1.0, BeatBus.strength)));
                    if (t - lastNoteAt >= 0.22f && notes.size() < 10 && rnd.nextFloat() < 0.8f) {
                        lastNoteAt = t;
                        spawnNote();
                    }
                    if (rnd.nextFloat() < 0.55f) {
                        spawnSparkles(1, null, null, 66f);
                    }
                }
            }
            musicActive = (nowSec - lastBeat) < 1.15;
            beatBpm = BeatBus.bpm;
        }
        float targetDance = (danceWanted && musicActive && !busy) ? 1f : 0f;
        if (danceWanted) {
            float rateD = targetDance > dance ? 5f : 2.2f;
            dance += (targetDance - dance) * Math.min(1f, dt * rateD);
            if (dance < 0.005f) dance = 0f;
            dancePulse *= (float) Math.exp(-dt * 5.2f);
            float hz = (beatBpm >= 55.0 && beatBpm <= 190.0) ? (float) (beatBpm / 60.0) : 1.9f;
            dancePhase += dt * hz;
        } else {
            dance = 0f;
            dancePulse = 0f;
        }

        float targetHappy = (petting || t < happyUntil || dance > 0.6f) ? 1f : 0f;
        float rate = targetHappy > happy ? 10f : 4.2f;
        happy += (targetHappy - happy) * Math.min(1f, dt * rate);

        float targetStartle = (jumpActive || flipActive || dragging) ? 1f : 0f;
        startle += (targetStartle - startle) * Math.min(1f, dt * 14f);

        float targetTail;
        if (jumpActive || flipActive) {
            targetTail = -26f + (float) Math.sin(t * 22f) * 5f;
        } else if (dragging) {
            targetTail = (float) Math.sin(t * 3.4f) * 4f;
        } else if (dance > 0.25f && !petting) {
            targetTail = (float) Math.sin(dancePhase * Math.PI * 2.0) * 17f * dance
                    + (float) Math.sin(t * 3f) * 4f;
        } else if (happy > 0.35f) {
            targetTail = (float) Math.sin(t * 9.5f) * 15f - 4f;
        } else {
            targetTail = (float) Math.sin(t * 2.1f) * 6f;
        }
        tailAngle += (targetTail - tailAngle) * Math.min(1f, dt * 12f);

        if (petting) {
            heartAccum += dt;
            float interval = 0.24f + rnd.nextFloat() * 0.08f;
            if (heartAccum >= interval) {
                heartAccum = 0f;
                spawnHeart(null, null);
            }
        }

        updateParticles(dt);

        // Моргание (иногда двойное) и независимые подёргивания ушей
        if (t >= nextBlink) {
            blinkStart = t;
            nextBlink = t + 2.0f + rnd.nextFloat() * 3.5f;
            if (rnd.nextFloat() < 0.28f) blinkQueue = 1;
        }
        if (blinkQueue > 0 && t >= blinkStart + 0.40f) blinkQueue = 0;
        if (t >= nextTwitchL) {
            twitchLStart = t;
            nextTwitchL = t + 1.8f + rnd.nextFloat() * 4.0f;
        }
        if (t >= nextTwitchR) {
            twitchRStart = t;
            nextTwitchR = t + 1.8f + rnd.nextFloat() * 4.0f;
        }

        // Лёгкий наклон головы к месту последнего касания
        if (!busy && (t - lastTouchTime) < 4.0f) {
            float lx = (lastSx - catX) / scale;
            float targetTilt = Math.max(-7.5f, Math.min(7.5f, (lx - 130f) / 15f));
            headTilt += (targetTilt - headTilt) * Math.min(1f, dt * 6f);
        } else {
            headTilt += (0f - headTilt) * Math.min(1f, dt * 7f);
        }

        // Мурчание: мягко нарастает при глажке и тает после неё
        float targetPurr = petting ? 1f : 0f;
        purr += (targetPurr - purr) * Math.min(1f, dt * (petting ? 6f : 2.6f));
        if (purr < 0.005f && !petting) purr = 0f;

        // Редкие искорки-звёздочки, когда котику хорошо
        if (t >= nextIdleSparkle) {
            nextIdleSparkle = t + 2.2f + rnd.nextFloat() * 2.6f;
            if (happy > 0.5f || dance > 0.4f || petting) {
                spawnSparkles(1 + rnd.nextInt(2), null, null, 60f);
            }
        }
    }

    private void updateParticles(float dt) {
        for (int i = notes.size() - 1; i >= 0; i--) {
            Note n = notes.get(i);
            n.age += dt;
            n.x += (n.vx + (float) Math.sin(n.age * 3.2f + n.phase) * 9f) * dt;
            n.y += n.vy * dt;
            if (n.age >= n.life) notes.remove(i);
        }
        for (int i = hearts.size() - 1; i >= 0; i--) {
            Heart h = hearts.get(i);
            h.age += dt;
            h.x += (h.vx + (float) Math.sin(h.age * 5f + h.phase) * 15f) * dt;
            h.y += h.vy * dt;
            h.vy *= (1f - 0.35f * dt);
            if (h.age >= h.life) hearts.remove(i);
        }
        for (int i = puffs.size() - 1; i >= 0; i--) {
            Puff f = puffs.get(i);
            f.age += dt;
            f.x += f.vx * dt;
            f.y += f.vy * dt;
            f.vx *= (1f - 2.2f * dt);
            f.vy *= (1f - 1.2f * dt);
            f.r += 10f * dt;
            if (f.age >= f.life) puffs.remove(i);
        }
        for (int i = sparkles.size() - 1; i >= 0; i--) {
            Sparkle s = sparkles.get(i);
            s.age += dt;
            s.x += (s.vx + (float) Math.sin(s.age * 6f + s.phase) * 10f) * dt;
            s.y += s.vy * dt;
            s.vy *= (1f - 1.1f * dt);
            if (s.age >= s.life) sparkles.remove(i);
        }
    }

    private void spawnSparkles(int count, Float x, Float y, float spread) {
        int[] cols = {0xFFFFE7A8, 0xFFFFD1E0, 0xFFFFF4C2, 0xFFE9D5FF, 0xFFFFFFFF};
        for (int i = 0; i < count; i++) {
            if (sparkles.size() >= 28) break;
            Sparkle s = new Sparkle();
            s.x = x == null ? 130f + (rnd.nextFloat() * 2f - 1f) * spread
                    : x + (rnd.nextFloat() * 2f - 1f) * spread * 0.5f;
            s.y = y == null ? 86f + rnd.nextFloat() * 104f
                    : y + (rnd.nextFloat() * 2f - 1f) * spread * 0.5f;
            s.vx = rnd.nextFloat() * 32f - 16f;
            s.vy = -(10f + rnd.nextFloat() * 24f);
            s.size = 3.2f + rnd.nextFloat() * 3.6f;
            s.phase = rnd.nextFloat() * (float) Math.PI * 2f;
            s.age = 0f;
            s.life = 0.55f + rnd.nextFloat() * 0.5f;
            s.color = cols[rnd.nextInt(cols.length)];
            sparkles.add(s);
        }
    }

    private void spawnNote() {
        int side = rnd.nextBoolean() ? 1 : -1;
        Note n = new Note();
        n.x = 130f + side * (34f + rnd.nextFloat() * 28f);
        n.y = 84f + rnd.nextFloat() * 44f;
        n.vx = side * (4f + rnd.nextFloat() * 8f);
        n.vy = -(24f + rnd.nextFloat() * 12f);
        n.size = 17f + rnd.nextFloat() * 8f;
        n.kind = rnd.nextFloat() < 0.4f ? 2 : 1;
        n.phase = rnd.nextFloat() * (float) Math.PI * 2f;
        n.age = 0f;
        n.life = 1.1f + rnd.nextFloat() * 0.55f;
        int[] cols = {0xFFFF6F91, 0xFFFF8FA8, 0xFFC084FC, 0xFFF472B6};
        n.color = cols[rnd.nextInt(cols.length)];
        notes.add(n);
    }

    private void spawnHeart(Float lx, Float ly) {
        float x, y;
        if (lx != null && ly != null) {
            x = lx;
            y = ly;
        } else if (petting) {
            x = Math.max(70f, Math.min(190f, lastPetLx + (rnd.nextFloat() * 44f - 22f)));
            y = Math.max(50f, Math.min(190f, lastPetLy - (12f + rnd.nextFloat() * 22f)));
        } else {
            x = 82f + rnd.nextFloat() * 96f;
            y = 80f + rnd.nextFloat() * 70f;
        }
        Heart h = new Heart();
        h.x = x;
        h.y = y;
        h.vx = rnd.nextFloat() * 20f - 10f;
        h.vy = -(28f + rnd.nextFloat() * 18f);
        h.size = 7.5f + rnd.nextFloat() * 5.5f;
        h.phase = rnd.nextFloat() * (float) Math.PI * 2f;
        h.age = 0f;
        h.life = 0.85f + rnd.nextFloat() * 0.5f;
        int[] cols = {0xFFFF6F91, 0xFFFF8FA8, 0xFFFF5577, 0xFFF472B6};
        h.color = cols[rnd.nextInt(cols.length)];
        hearts.add(h);
    }

    private void spawnLandingPuffs() {
        for (int side = -1; side <= 1; side += 2) {
            for (int k = 0; k < 3; k++) {
                Puff f = new Puff();
                f.x = 130f + side * (42f + rnd.nextFloat() * 24f);
                f.y = 236f - rnd.nextFloat() * 8f;
                f.vx = side * (28f + rnd.nextFloat() * 30f);
                f.vy = -(6f + rnd.nextFloat() * 16f);
                f.r = 3.5f + rnd.nextFloat() * 4.0f;
                f.age = 0f;
                f.life = 0.26f + rnd.nextFloat() * 0.16f;
                puffs.add(f);
            }
        }
    }

    // ------------------------------------------------------------- hit tests
    private boolean isOverCat(float lx, float ly) {
        float hx = (lx - 130f) / 75f, hy = (ly - 110f) / 64f;
        if (hx * hx + hy * hy <= 1f) return true;
        float bx = (lx - 130f) / 69f, by = (ly - 185f) / 59f;
        if (bx * bx + by * by <= 1f) return true;
        if (lx >= 160f && lx <= 240f && ly >= 122f && ly <= 234f) return true; // хвост
        if (lx >= 88f && lx <= 172f && ly >= 214f && ly <= 242f) return true; // лапки
        if (dangle > 0.05f) {
            if (lx >= 148f && lx <= 204f && ly >= 210f && ly <= 262f) return true; // висячий хвост
            if (lx >= 82f && lx <= 190f && ly >= 220f && ly <= 262f) return true;  // висячие лапки
        }
        return false;
    }

    private boolean inGear(float x, float y) {
        float dx = x - gearX, dy = y - gearY;
        return dx * dx + dy * dy <= (gearR + 10f * density) * (gearR + 10f * density);
    }

    // ---------------------------------------------------------------- touch
    @Override
    public boolean onTouchEvent(MotionEvent e) {
        int action = e.getActionMasked();
        float sx = e.getX();
        float sy = e.getY();
        if (action == MotionEvent.ACTION_DOWN) {
            lastTouchTime = t;
            if (inGear(sx, sy)) {
                gearPressed = true;
                return true;
            }
            return pressDown(sx, sy);
        }
        if (action == MotionEvent.ACTION_MOVE) {
            lastTouchTime = t;
            if (gearPressed) return true;
            if (e.getPointerCount() > 1) {
                // Второй палец во время переноски — просто игнорируем лишние точки
                if (pressed || dragging) return true;
                return true;
            }
            return pressMove(sx, sy);
        }
        if (action == MotionEvent.ACTION_UP) {
            lastTouchTime = t;
            if (gearPressed) {
                gearPressed = false;
                if (inGear(sx, sy)) openSettings();
                return true;
            }
            return pressUp(sx, sy);
        }
        if (action == MotionEvent.ACTION_CANCEL) {
            if (gearPressed) {
                gearPressed = false;
                return true;
            }
            if (dragging) {
                endDrag();
            } else if (pressed) {
                finishPress(true);
            }
            return true;
        }
        return super.onTouchEvent(e);
    }

    private boolean pressDown(float sx, float sy) {
        if (jumpActive || flipActive) return true;
        pressed = true;
        float lx = (sx - catX) / scale;
        float ly = (sy - catY) / scale;
        pressOnCat = isOverCat(lx, ly);
        pressSx = sx;
        pressSy = sy;
        pressLx = lx;
        pressLy = ly;
        lastSx = sx;
        lastSy = sy;
        lastPetLx = lx;
        lastPetLy = ly;
        pressTime = t;
        movedDist = 0f;
        petActivated = false;
        return true;
    }

    private boolean pressMove(float sx, float sy) {
        if (!pressed) return false;
        if (dragging) {
            updateDrag(sx, sy);
            return true;
        }
        float dx = sx - lastSx;
        float dy = sy - lastSy;
        movedDist += (float) Math.hypot(dx, dy);
        lastSx = sx;
        lastSy = sy;

        float lx = (sx - catX) / scale;
        float ly = (sy - catY) / scale;
        lastPetLx = lx;
        lastPetLy = ly;

        if (!petActivated) {
            float up = (pressSy - sy) / scale;
            if (pressOnCat && up >= PICKUP_UP && movedDist / scale >= PICKUP_UP) {
                startDrag(sx, sy);
                return true;
            }
        }

        boolean over = isOverCat(lx, ly);
        if (!petActivated && movedDist / scale >= 8f && pressOnCat && over) {
            petActivated = true;
            beginPetting();
            spawnHeart(lx, ly);
            spawnHeart(lx, ly);
            spawnHeart(lx, ly);
        } else if (petActivated) {
            if (over) {
                if (!petting) beginPetting();
            } else {
                if (petting) {
                    petting = false;
                    sound.stopPurr();
                    happyUntil = t + 0.45f;
                }
                float distFromPress = (float) Math.hypot((sx - pressSx) / scale, (sy - pressSy) / scale);
                if (pressOnCat && distFromPress >= 26f) startDrag(sx, sy);
            }
        } else if (pressOnCat && !over && movedDist / scale >= 22f) {
            startDrag(sx, sy);
        }
        return true;
    }

    private void beginPetting() {
        petting = true;
        happyUntil = 0f;
        heartAccum = 0f;
        sound.startPurr();
    }

    private boolean pressUp(float sx, float sy) {
        lastSx = sx;
        lastSy = sy;
        if (dragging) {
            endDrag();
            return true;
        }
        if (pressed) finishPress(false);
        return true;
    }

    private void finishPress(boolean cancelled) {
        if (dragging) {
            endDrag();
            return;
        }
        if (!pressed) return;
        boolean wasPressed = pressed;
        boolean wasPet = petActivated;
        float moved = movedDist;
        float elapsed = t - pressTime;

        pressed = false;
        if (petting) {
            petting = false;
            sound.stopPurr();
            happyUntil = t + 0.55f;
        }
        petActivated = false;

        if (wasPressed && !cancelled && !wasPet && pressOnCat
                && moved / scale < 8f && elapsed < 0.5f
                && !jumpActive && !flipActive) {
            startJump(pressLx);
        }
    }

    // ----------------------------------------------------- drag / flip / jump
    private void startDrag(float sx, float sy) {
        if (dragging || jumpActive || flipActive) return;
        if (petting) {
            petting = false;
            sound.stopPurr();
        }
        happyUntil = 0f;
        petActivated = true; // подавляет прыжок при отпускании
        dragging = true;
        dragStartedAt = t;
        dragGrabDx = sx - catX;
        dragGrabDy = sy - catY;
        dragSamples.clear();
        dragSamples.add(new float[]{t, sx, sy});
        dragSpeed = 0f;
        dragVx = 0f;
        sound.playMrrp();
    }

    private void updateDrag(float sx, float sy) {
        if (!dragging) return;
        if (!dragSamples.isEmpty() && t - dragSamples.get(dragSamples.size() - 1)[0] > 0.06f) {
            dragSamples.clear();
        }
        dragSamples.add(new float[]{t, sx, sy});
        while (dragSamples.size() > 2 && t - dragSamples.get(0)[0] > 0.06f) {
            dragSamples.remove(0);
        }
        float winSpeed = 0f;
        if (dragSamples.size() >= 2) {
            float[] first = dragSamples.get(0);
            float dt = t - first[0];
            if (dt > 0.004f) {
                dragVx = (sx - first[1]) / dt;
                winSpeed = (float) Math.hypot(sx - first[1], sy - first[2]) / dt;
            }
        }
        float instSpeed = 0f;
        if (dragSamples.size() >= 2) {
            float[] prev = dragSamples.get(dragSamples.size() - 2);
            float dt1 = t - prev[0];
            if (dt1 > 0.001f) {
                instSpeed = (float) Math.hypot(sx - prev[1], sy - prev[2]) / dt1;
            }
        }
        dragSpeed = Math.max(winSpeed, instSpeed);

        float nx = sx - dragGrabDx;
        float ny = sy - dragGrabDy;
        float maxX = Math.max(0f, getWidth() - CAT * scale);
        nx = Math.max(0f, Math.min(maxX, nx));
        ny = Math.max(0f, Math.min(floorY, ny));
        catX = nx;
        catY = ny;

        // Резкий рывок пальцем — котик выскальзывает и падает с сальто
        if (t - dragStartedAt >= 0.08f && dragSpeed >= SLIP_SPEED * scale) {
            slipFromDrag();
        }
    }

    private void slipFromDrag() {
        if (!dragging) return;
        dragging = false;
        pressed = false;
        petActivated = false;
        float drift = Math.max(-120f, Math.min(120f, dragVx / scale * 0.10f));
        startFall(true, true, drift);
    }

    private void endDrag() {
        if (!dragging) {
            pressed = false;
            petActivated = false;
            return;
        }
        dragging = false;
        pressed = false;
        petActivated = false;
        float heightLogical = (floorY - catY) / scale;
        if (heightLogical >= FLIP_MIN_HEIGHT) {
            float drift = Math.max(-110f, Math.min(110f, dragVx / scale * 0.08f));
            startFall(true, true, drift);
        } else {
            startFall(false, false, 0f);
        }
    }

    private void startFall(boolean spin, boolean noisy, float driftLogical) {
        if (jumpActive || flipActive) return;
        if (petting) {
            petting = false;
            sound.stopPurr();
        }
        happyUntil = 0f;

        float sx = catX;
        float sy = catY;
        float maxX = Math.max(0f, getWidth() - CAT * scale);
        float tx = Math.max(0f, Math.min(maxX, sx + driftLogical * scale));
        float ty = floorY;
        float heightPx = Math.max(0f, ty - sy);

        if (heightPx < 0.5f) {
            catX = tx;
            catY = ty;
            landedAt = t;
            spawnLandingPuffs();
            return;
        }

        if (noisy) sound.playMeow();

        float heightLogical = heightPx / scale;
        float dur = Math.max(0.28f, Math.min(0.95f, 0.26f + heightLogical / 1500f));
        int dir = driftLogical >= 0f ? -1 : 1;
        if (Math.abs(driftLogical) < 1e-4f) dir = dragVx >= 0f ? -1 : 1;

        hearts.clear();
        heartAccum = 0f;
        flipSx = sx;
        flipSy = sy;
        flipTx = tx;
        flipTy = ty;
        flipT = 0f;
        flipDur = dur;
        flipSpin = spin ? dir * 360f : 0f;
        flipActive = true;
        flipProgress = 0f;
        flipAngle = 0f;
        landedAt = -10f;
        startle = Math.max(startle, 0.6f);
    }

    private void startJump(float clickLocalX) {
        if (jumpActive || flipActive) return;
        petting = false;
        sound.stopPurr();
        happyUntil = 0f;
        sound.playMeow();

        float dx = 130f - clickLocalX;
        int preferDir = dx >= 0f ? 1 : -1;
        if (Math.abs(dx) < 8f) preferDir = rnd.nextBoolean() ? 1 : -1;

        float maxX = Math.max(0f, getWidth() - CAT * scale);
        float sx = catX;
        float sy = catY;
        float dist = (105f + rnd.nextFloat() * 60f) * scale;
        float tx = Math.max(0f, Math.min(maxX, sx + preferDir * dist));
        if (Math.abs(tx - sx) < 40f * scale) {
            float alt = Math.max(0f, Math.min(maxX, sx - preferDir * dist));
            if (Math.abs(alt - sx) > Math.abs(tx - sx)) tx = alt;
        }
        float ty = Math.max(0f, Math.min(floorY, sy));
        int dir;
        if (Math.abs(tx - sx) < 1f) dir = preferDir;
        else dir = tx > sx ? 1 : -1;

        hearts.clear();
        heartAccum = 0f;
        jumpSx = sx;
        jumpSy = sy;
        jumpTx = tx;
        jumpTy = ty;
        jumpT = 0f;
        jumpDur = 0.58f + rnd.nextFloat() * 0.12f;
        jumpHeight = (72f + rnd.nextFloat() * 24f) * scale;
        jumpDir = dir;
        jumpActive = true;
        jumpProgress = 0f;
        landedAt = -10f;
        startle = Math.max(startle, 0.55f);
    }

    // ---------------------------------------------------------------- paint
    @Override
    protected void onDraw(Canvas canvas) {
        int w = getWidth();
        int h = getHeight();
        if (w == 0 || h == 0) return;

        canvas.drawRect(0f, 0f, w, h, bgPaint);

        float time = t;
        boolean busy = jumpActive || flipActive || dragging;
        float blink = 1f;
        if (!busy && happy < 0.45f) {
            int blinkCount = blinkQueue > 0 ? 2 : 1;
            for (int bi = 0; bi < blinkCount; bi++) {
                float bp = (time - blinkStart - bi * 0.26f) / 0.14f;
                if (bp >= 0f && bp <= 1f) {
                    blink = Math.min(blink, Math.max(0f, 1f - (float) Math.sin(Math.PI * bp)));
                }
            }
        }
        float earTwitchL = 0f;
        float tp = (time - twitchLStart) / 0.24f;
        if (tp >= 0f && tp <= 1f) {
            earTwitchL = 10f * (float) Math.sin(tp * Math.PI) * (float) Math.sin(tp * Math.PI * 3f);
        }
        float earTwitchR = 0f;
        tp = (time - twitchRStart) / 0.24f;
        if (tp >= 0f && tp <= 1f) {
            earTwitchR = 10f * (float) Math.sin(tp * Math.PI) * (float) Math.sin(tp * Math.PI * 3f);
        }

        float breath = (float) Math.sin(time * 2.2f);
        float squashX = 1f + 0.004f * breath;
        float squashY = 1f + 0.014f * breath;
        float headBob = 1.4f * (float) Math.sin(time * 2.2f - 0.5f);
        float tilt = (float) Math.sin(time * 1.25f) * 0.9f * (1f - 0.5f * Math.min(1f, happy));
        float air = 0f;

        if (dangle > 0.01f) {
            float d = dangle;
            squashY *= 1f + 0.045f * d;
            squashX *= 1f - 0.025f * d;
            tilt += (float) Math.sin(time * 4.2f) * 2.4f * d;
            headBob *= (1f - 0.6f * d);
        }

        if (jumpActive) {
            float pj = jumpProgress;
            air = (float) Math.sin(Math.PI * pj);
            tilt = jumpDir * 15f * (float) Math.sin(Math.PI * pj);
            squashX = 1f + 0.06f * air;
            squashY = 1f - 0.045f * air;
            headBob *= (1f - air);
        } else if (flipActive) {
            air = 1f;
            squashX = 1.03f;
            squashY = 0.985f;
            headBob = 0f;
        } else {
            float dl = time - landedAt;
            if (dl >= 0f && dl < 0.7f) {
                float s = (float) Math.exp(-dl * 11f) * (float) Math.cos(dl * 26f);
                squashX *= 1f + 0.11f * s;
                squashY *= 1f - 0.15f * s;
            }
        }

        // Танец под музыку: покачивание в такт + подскок на удар + сжатие/растяжение
        float danceOffset = 0f;
        if (dance > 0.01f && !busy) {
            float d = dance;
            float beat = Math.min(1.2f, dancePulse);
            float swing = (float) Math.sin(dancePhase * Math.PI * 2.0);
            tilt += swing * 7.5f * d;
            danceOffset = (2f + 9.5f * beat) * d;
            squashX *= 1f + 0.045f * beat * d;
            squashY *= 1f - 0.06f * beat * d;
            headBob = headBob * (1f - 0.5f * d)
                    + (float) Math.sin(dancePhase * Math.PI * 4.0 + 0.7) * 3.4f * d
                    + beat * 2.2f * d;
        }

        float pupilDx, pupilDy;
        if (dragging || dangle > 0.35f) {
            pupilDx = (float) Math.sin(time * 21f) * 1.8f;
            pupilDy = (float) Math.sin(time * 15.7f + 0.8f) * 1.4f;
        } else if (t - lastTouchTime < 6f) {
            float lx = (lastSx - catX) / scale;
            float ly = (lastSy - catY) / scale;
            float ndx = Math.max(-1f, Math.min(1f, (lx - 130f) / 85f));
            float ndy = Math.max(-1f, Math.min(1f, (ly - 112f) / 85f));
            pupilDx = ndx * 3.2f;
            pupilDy = ndy * 2.4f;
        } else {
            pupilDx = (float) Math.sin(time * 0.7f) * 1.6f;
            pupilDy = (float) Math.cos(time * 0.53f) * 1.0f;
        }

        float purrNow = Math.min(1f, purr);
        float pawKnead = petting ? purrNow : 0f;
        float whiskerSway = 1.2f * (float) Math.sin(time * 1.9f);

        canvas.save();
        canvas.translate(catX, catY);
        canvas.scale(scale, scale);

        if (flipActive) {
            canvas.rotate(flipAngle, 130f, 150f);
        }
        if (danceOffset > 0f) {
            canvas.translate(0f, -danceOffset);
        }

        renderer.drawCat(canvas, pal, time, blink, happy, startle, tailAngle,
                earTwitchL, 0f, -earTwitchR,
                pupilDx, pupilDy, squashX, squashY, tilt, air, headBob, dangle,
                !(dragging || flipActive || dangle > 0.05f),
                headTilt, whiskerSway, pawKnead, purrNow);

        // Капелька пота у испуганного котика на весу
        if (dangle > 0.15f) {
            float da = Math.max(0f, Math.min(1f, dangle));
            float dx = 202f + 2.5f * (float) Math.sin(time * 4f);
            float dy = 84f + 3.5f * (float) Math.sin(time * 5.3f + 0.5f);
            fxPath.reset();
            fxPath.moveTo(dx, dy - 8f);
            fxPath.quadTo(dx + 6f, dy + 2f, dx, dy + 6f);
            fxPath.quadTo(dx - 6f, dy + 2f, dx, dy - 8f);
            uiPaint.setStyle(Paint.Style.FILL);
            uiPaint.setColor(Palettes.withAlpha(0xFFAFDCFA, (int) (200 * da)));
            canvas.drawPath(fxPath, uiPaint);
            uiPaint.setStyle(Paint.Style.STROKE);
            uiPaint.setStrokeWidth(1.6f);
            uiPaint.setColor(Palettes.withAlpha(0xFF78B4E6, (int) (210 * da)));
            canvas.drawPath(fxPath, uiPaint);
        }

        // Пыль при приземлении
        uiPaint.setStyle(Paint.Style.FILL);
        for (Puff f : puffs) {
            float k = f.age / f.life;
            int a = (int) (150f * (float) Math.pow(1f - k, 1.4f));
            uiPaint.setColor(Palettes.withAlpha(0xFFFAF7FA, a));
            fxRect.set(f.x - f.r, f.y - f.r * 0.8f, f.x + f.r, f.y + f.r * 0.8f);
            canvas.drawOval(fxRect, uiPaint);
        }

        // Сердечки
        for (Heart heart : hearts) {
            float k = heart.age / heart.life;
            int alpha = (int) (255f * Math.min(1f, heart.age / 0.10f) * (float) Math.pow(1f - k, 0.8f));
            if (alpha <= 0) continue;
            float pop = 0.65f + 0.35f * Math.min(1f, heart.age / 0.16f);
            float rot = (float) Math.sin(heart.age * 4.5f + heart.phase) * 14f;
            drawHeart(canvas, heart.x, heart.y, heart.size * pop, rot, heart.color, alpha);
        }

        // Искринки-звёздочки: мягкое сияние при радости, танце и приземлении
        for (Sparkle sp : sparkles) {
            float k = sp.age / sp.life;
            float fade = Math.min(1f, sp.age / 0.10f) * (float) Math.pow(1f - k, 1.2f);
            if (fade <= 0f) continue;
            float twinkle = 0.55f + 0.45f * (float) Math.sin(sp.age * 9f + sp.phase);
            float size = sp.size * (0.55f + 0.45f * twinkle);
            int alpha = (int) (235f * fade * (0.55f + 0.45f * twinkle));
            uiPaint.setStyle(Paint.Style.FILL);
            uiPaint.setColor(Palettes.withAlpha(sp.color, (int) (alpha * 0.28f)));
            fxRect.set(sp.x - size * 1.7f, sp.y - size * 1.7f, sp.x + size * 1.7f, sp.y + size * 1.7f);
            canvas.drawOval(fxRect, uiPaint);
            uiPaint.setColor(Palettes.withAlpha(sp.color, alpha));
            fxPath.reset();
            fxPath.moveTo(sp.x, sp.y - size);
            fxPath.quadTo(sp.x + size * 0.18f, sp.y - size * 0.18f, sp.x + size, sp.y);
            fxPath.quadTo(sp.x + size * 0.18f, sp.y + size * 0.18f, sp.x, sp.y + size);
            fxPath.quadTo(sp.x - size * 0.18f, sp.y + size * 0.18f, sp.x - size, sp.y);
            fxPath.quadTo(sp.x - size * 0.18f, sp.y - size * 0.18f, sp.x, sp.y - size);
            canvas.drawPath(fxPath, uiPaint);
        }

        // Нотки, летящие вверх в такт музыке
        for (Note n : notes) {
            float k = n.age / n.life;
            int alpha = (int) (255f * Math.min(1f, n.age / 0.12f) * (float) Math.pow(1f - k, 0.9f));
            if (alpha <= 0) continue;
            float pop = 0.7f + 0.3f * Math.min(1f, n.age / 0.14f);
            float rot = (float) Math.sin(n.age * 3.8f + n.phase) * 16f;
            drawNote(canvas, n.x, n.y, n.size * pop, rot, n.color, alpha, n.kind);
        }

        // Восклицательный знак при испуге
        float bangAlpha = 0f;
        float bangX = 202f, bangY = 66f;
        float bangPop = 1f;
        float bangRot = 13f;
        if (jumpActive) {
            float pj = jumpProgress;
            if (pj < 0.85f) {
                bangAlpha = pj < 0.55f ? 255f : 255f * (1f - (pj - 0.55f) / 0.30f);
                bangPop = 0.55f + 0.45f * Math.min(1f, pj / 0.12f);
                bangY = 66f - 10f * Math.min(1f, pj * 5f);
            }
        } else if (dragging) {
            bangAlpha = 255f;
            bangPop = 0.94f + 0.08f * (float) Math.sin(time * 26f);
            bangX += (float) Math.sin(time * 41f) * 2.2f;
            bangRot = 13f + (float) Math.sin(time * 37f) * 6f;
        } else if (flipActive && flipProgress < 0.55f) {
            float fp = flipProgress;
            bangAlpha = fp < 0.30f ? 255f : 255f * (1f - (fp - 0.30f) / 0.25f);
        }
        if (bangAlpha > 0f) {
            int alpha = Math.max(0, Math.min(255, (int) bangAlpha));
            canvas.save();
            canvas.translate(bangX, bangY);
            canvas.rotate(bangRot);
            canvas.scale(bangPop, bangPop);
            uiPaint.setStyle(Paint.Style.FILL);
            uiPaint.setColor(Palettes.withAlpha(0xFFFF5C66, alpha));
            fxRect.set(-5f, -34f, 5f, -7f);
            canvas.drawRoundRect(fxRect, 5f, 5f, uiPaint);
            canvas.drawCircle(0f, 4f, 5.6f, uiPaint);
            uiPaint.setStyle(Paint.Style.STROKE);
            uiPaint.setStrokeWidth(2.6f);
            uiPaint.setStrokeCap(Paint.Cap.ROUND);
            uiPaint.setStrokeJoin(Paint.Join.ROUND);
            uiPaint.setColor(Palettes.withAlpha(pal.outline, alpha));
            fxRect.set(-5f, -34f, 5f, -7f);
            canvas.drawRoundRect(fxRect, 5f, 5f, uiPaint);
            canvas.drawCircle(0f, 4f, 5.6f, uiPaint);
            canvas.restore();
        }

        canvas.restore();

        drawUi(canvas, w, h);
    }

    private void drawNote(Canvas c, float x, float y, float s, float rotDeg, int color, int alpha, int kind) {
        int col = Palettes.withAlpha(color, alpha);
        c.save();
        c.translate(x, y);
        c.rotate(rotDeg);
        uiPaint.setColor(col);
        if (kind == 2) {
            c.save();
            c.translate(-s * 0.32f, s * 0.34f);
            c.rotate(-22f);
            uiPaint.setStyle(Paint.Style.FILL);
            c.drawOval(-s * 0.30f, -s * 0.21f, s * 0.30f, s * 0.21f, uiPaint);
            c.restore();
            c.save();
            c.translate(s * 0.38f, s * 0.20f);
            c.rotate(-22f);
            c.drawOval(-s * 0.30f, -s * 0.21f, s * 0.30f, s * 0.21f, uiPaint);
            c.restore();
            uiPaint.setStyle(Paint.Style.STROKE);
            uiPaint.setStrokeCap(Paint.Cap.ROUND);
            uiPaint.setStrokeWidth(s * 0.17f);
            c.drawLine(-s * 0.04f, s * 0.26f, -s * 0.04f, -s * 0.46f, uiPaint);
            c.drawLine(s * 0.66f, s * 0.12f, s * 0.66f, -s * 0.60f, uiPaint);
            uiPaint.setStyle(Paint.Style.FILL);
            notePath.reset();
            notePath.moveTo(-s * 0.10f, -s * 0.44f);
            notePath.lineTo(s * 0.72f, -s * 0.62f);
            notePath.lineTo(s * 0.72f, -s * 0.44f);
            notePath.lineTo(-s * 0.10f, -s * 0.26f);
            notePath.close();
            c.drawPath(notePath, uiPaint);
        } else {
            c.save();
            c.translate(-s * 0.10f, s * 0.38f);
            c.rotate(-22f);
            uiPaint.setStyle(Paint.Style.FILL);
            c.drawOval(-s * 0.30f, -s * 0.21f, s * 0.30f, s * 0.21f, uiPaint);
            c.restore();
            uiPaint.setStyle(Paint.Style.STROKE);
            uiPaint.setStrokeCap(Paint.Cap.ROUND);
            uiPaint.setStrokeWidth(s * 0.17f);
            c.drawLine(s * 0.14f, s * 0.32f, s * 0.14f, -s * 0.56f, uiPaint);
            uiPaint.setStyle(Paint.Style.FILL);
            notePath.reset();
            notePath.moveTo(s * 0.14f, -s * 0.56f);
            notePath.cubicTo(s * 0.28f, -s * 0.42f, s * 0.58f, -s * 0.34f, s * 0.50f, -s * 0.02f);
            notePath.cubicTo(s * 0.52f, -s * 0.26f, s * 0.34f, -s * 0.30f, s * 0.14f, -s * 0.34f);
            notePath.close();
            c.drawPath(notePath, uiPaint);
        }
        c.restore();
    }

    private void drawHeart(Canvas c, float x, float y, float s, float rotDeg, int color, int alpha) {
        c.save();
        c.translate(x, y);
        c.rotate(rotDeg);
        heartPath.reset();
        heartPath.moveTo(0f, s * 0.9f);
        heartPath.cubicTo(-s * 1.4f, 0f, -s * 0.85f, -s * 1.15f, 0f, -s * 0.35f);
        heartPath.cubicTo(s * 0.85f, -s * 1.15f, s * 1.4f, 0f, 0f, s * 0.9f);
        uiPaint.setStyle(Paint.Style.FILL);
        uiPaint.setColor(Palettes.withAlpha(color, alpha));
        c.drawPath(heartPath, uiPaint);
        uiPaint.setColor(Palettes.withAlpha(0xFFFFFFFF, (int) (alpha * 0.55f)));
        c.drawCircle(-s * 0.42f, -s * 0.50f, s * 0.22f * 0.9f, uiPaint);
        c.restore();
    }

    private void drawUi(Canvas c, int w, int h) {
        // Подсказка в первый запуск
        float hintAlpha = 0f;
        if (t < 8f) {
            hintAlpha = t < 5.5f ? 1f : 1f - (t - 5.5f) / 2.5f;
        }
        float sx = 20f * density;
        float sy = 30f * density;
        if (hintAlpha > 0.01f) {
            float r = 15f * density;
            uiPaint.setStyle(Paint.Style.FILL);
            uiPaint.setColor(Palettes.withAlpha(0xFFFFFFFF, (int) (175 * hintAlpha)));
            float pillRight = Math.min(sx + 330f * density, w - 68f * density);
            fxRect.set(sx - 10f * density, sy - r, pillRight, sy + 2.2f * r + 2f * density);
            c.drawRoundRect(fxRect, 16f * density, 16f * density, uiPaint);
            textPaint.setColor(Palettes.withAlpha(0xFF7A5560, (int) (255 * hintAlpha)));
            textPaint.setTextSize(13.5f * density);
            textPaint.setFakeBoldText(true);
            textPaint.setTextAlign(Paint.Align.LEFT);
            c.drawText("Гладьте котика  •  тап — прыжок", sx + 4f * density, sy + 4f * density, textPaint);
            textPaint.setTextSize(12f * density);
            textPaint.setFakeBoldText(false);
            textPaint.setColor(Palettes.withAlpha(0xFF9A6E7A, (int) (255 * hintAlpha)));
            c.drawText("Потяните вверх — испугается; отпустите повыше — сальто", sx + 4f * density, sy + 21f * density, textPaint);
        }

        // Кнопка настроек
        uiPaint.setStyle(Paint.Style.FILL);
        uiPaint.setColor(0xB3FFFFFF);
        c.drawCircle(gearX, gearY, gearR, uiPaint);
        uiPaint.setStyle(Paint.Style.STROKE);
        uiPaint.setStrokeWidth(2f * density);
        uiPaint.setColor(0x99E7C0D0);
        c.drawCircle(gearX, gearY, gearR, uiPaint);
        // Шестерёнка
        uiPaint.setStyle(Paint.Style.STROKE);
        uiPaint.setStrokeWidth(2.6f * density);
        uiPaint.setStrokeCap(Paint.Cap.ROUND);
        uiPaint.setColor(0xFF7A5560);
        c.drawCircle(gearX, gearY, 6.2f * density, uiPaint);
        for (int i = 0; i < 8; i++) {
            double a = i * Math.PI / 4.0;
            float cs = (float) Math.cos(a), sn = (float) Math.sin(a);
            c.drawLine(gearX + cs * 8.2f * density, gearY + sn * 8.2f * density,
                    gearX + cs * 11.2f * density, gearY + sn * 11.2f * density, uiPaint);
        }

        // Точка-индикатор выключенного звука
        if (!soundEnabled) {
            float bx = gearX + 14f * density;
            float by = gearY - 14f * density;
            uiPaint.setStyle(Paint.Style.FILL);
            uiPaint.setColor(0xFFE05666);
            c.drawCircle(bx, by, 5f * density, uiPaint);
        }
    }

    // ------------------------------------------------------------- settings
    private void openSettings() {
        Context ctx = getContext();
        int pad = (int) (22f * density);
        LinearLayout root = new LinearLayout(ctx);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(ctx);
        title.setText("Настройки котика");
        title.setTextSize(20f);
        title.setTextColor(0xFF3D2B2B);
        title.setPadding(0, 0, 0, (int) (10f * density));
        root.addView(title);

        TextView sub1 = new TextView(ctx);
        sub1.setText("Раскраска");
        sub1.setTextSize(14f);
        sub1.setTextColor(0xFF8A6570);
        sub1.setPadding(0, 0, 0, (int) (4f * density));
        root.addView(sub1);

        RadioGroup group = new RadioGroup(ctx);
        group.setOrientation(LinearLayout.VERTICAL);
        int checkedId = 0;
        for (int i = 0; i < Palettes.ALL.length; i++) {
            RadioButton rb = new RadioButton(ctx);
            rb.setId(1000 + i);
            rb.setText(Palettes.ALL[i].name);
            rb.setTextSize(16f);
            rb.setTextColor(0xFF3D2B2B);
            group.addView(rb);
            if (Palettes.ALL[i].id.equals(pal.id)) checkedId = 1000 + i;
        }
        group.check(checkedId);
        group.setOnCheckedChangeListener(new RadioGroup.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(RadioGroup g, int id) {
                int idx = id - 1000;
                if (idx < 0 || idx >= Palettes.ALL.length) return;
                pal = Palettes.ALL[idx];
                prefs.edit().putString("palette", pal.id).apply();
                invalidate();
            }
        });
        root.addView(group);

        CheckBox soundBox = new CheckBox(ctx);
        soundBox.setText("Звуки (мурчание, мяу, мррр)");
        soundBox.setTextSize(16f);
        soundBox.setTextColor(0xFF3D2B2B);
        soundBox.setChecked(soundEnabled);
        soundBox.setPadding(0, (int) (8f * density), 0, (int) (8f * density));
        soundBox.setOnCheckedChangeListener((buttonView, isChecked) -> {
            soundEnabled = isChecked;
            sound.setEnabled(isChecked);
            prefs.edit().putBoolean("sound", isChecked).apply();
            if (isChecked) sound.playConfirm();
            invalidate();
        });
        root.addView(soundBox);

        CheckBox danceBoxLocal = new CheckBox(ctx);
        danceBoxLocal.setText("Танцевать под музыку на устройстве");
        danceBoxLocal.setTextSize(16f);
        danceBoxLocal.setTextColor(0xFF3D2B2B);
        danceBoxLocal.setChecked(danceWanted);
        danceBoxLocal.setPadding(0, 0, 0, (int) (8f * density));
        danceBoxLocal.setOnCheckedChangeListener((buttonView, isChecked) -> {
            if (isChecked == danceWanted) return;
            Context c = getContext();
            if (c instanceof MainActivity) {
                ((MainActivity) c).requestDanceEnabled(isChecked);
            } else {
                setDanceWanted(isChecked);
            }
        });
        danceBox = danceBoxLocal;
        root.addView(danceBoxLocal);

        ScrollView scroll = new ScrollView(ctx);
        scroll.addView(root);

        new AlertDialog.Builder(ctx)
                .setView(scroll)
                .setPositiveButton("Готово", null)
                .show();
    }
}
