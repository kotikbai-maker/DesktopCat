package com.kotikbai.desktopcat;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.SoundPool;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Мягкие звуки котика: мурчание (зациклено), «мррр» при взятии на руки и три «мяу». */
public final class SoundBank {
    private final SoundPool pool;
    private final int purrId;
    private final int mrrpId;
    private final int[] meowIds = new int[3];
    private final Random rnd = new Random();
    private boolean enabled = true;
    private boolean purring = false;
    private int purrStream = 0;
    private int lastMeow = -1;

    public SoundBank(Context ctx) {
        AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
        pool = new SoundPool.Builder().setMaxStreams(4).setAudioAttributes(attrs).build();
        purrId = pool.load(ctx, R.raw.purr, 1);
        mrrpId = pool.load(ctx, R.raw.mrrp, 1);
        meowIds[0] = pool.load(ctx, R.raw.meow1, 1);
        meowIds[1] = pool.load(ctx, R.raw.meow2, 1);
        meowIds[2] = pool.load(ctx, R.raw.meow3, 1);
    }

    public void setEnabled(boolean value) {
        enabled = value;
        if (!enabled) {
            stopPurr();
            pool.autoPause();
        } else {
            pool.autoResume();
        }
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void startPurr() {
        if (!enabled || purring) return;
        purring = true;
        purrStream = pool.play(purrId, 1f, 1f, 1, -1, 1f);
    }

    public void stopPurr() {
        if (!purring) return;
        purring = false;
        if (purrStream != 0) {
            pool.stop(purrStream);
            purrStream = 0;
        }
    }

    public void playMrrp() {
        if (!enabled) return;
        stopPurr();
        pool.play(mrrpId, 1f, 1f, 2, 0, 1f);
    }

    public void playMeow() {
        if (!enabled) return;
        stopPurr();
        int idx = rnd.nextInt(3);
        if (idx == lastMeow) idx = (idx + 1 + rnd.nextInt(2)) % 3;
        lastMeow = idx;
        pool.play(meowIds[idx], 1f, 1f, 2, 0, 1f);
    }

    /** Мягкое подтверждение при включении звука в настройках. */
    public void playConfirm() {
        if (!enabled) return;
        pool.play(meowIds[1], 0.9f, 0.9f, 2, 0, 1f);
    }

    public void onPause() {
        stopPurr();
        pool.autoPause();
    }

    public void onResume() {
        if (enabled) pool.autoResume();
    }

    public void release() {
        stopPurr();
        pool.release();
    }
}
