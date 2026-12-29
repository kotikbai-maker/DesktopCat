package com.kotikbai.desktopcat;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioPlaybackCaptureConfiguration;
import android.media.AudioRecord;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;

/**
 * Foreground-сервис «котик слушает музыку»: захват звука воспроизведения
 * (AudioPlaybackCapture, Android 10+) и детектор бита. Состояние кладёт в BeatBus.
 */
public final class MusicService extends Service {
    public static final String ACTION_START = "com.kotikbai.desktopcat.action.START";
    public static final String ACTION_STOP = "com.kotikbai.desktopcat.action.STOP";
    public static final String EXTRA_RESULT_CODE = "resultCode";
    public static final String EXTRA_RESULT_DATA = "resultData";

    private static final String CHANNEL_ID = "desktopcat_music";
    private static final int NOTIF_ID = 4201;
    private static final int SAMPLE_RATE = 44100;

    private static volatile boolean running = false;

    private MediaProjection projection;
    private AudioRecord record;
    private Thread worker;
    private volatile boolean stopRequested = false;

    public static boolean isRunning() {
        return running;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null && Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID, "Танец под музыку", NotificationManager.IMPORTANCE_LOW);
            ch.setDescription("Котик слушает музыку на устройстве и пританцовывает в такт");
            nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification() {
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            b = new Notification.Builder(this, CHANNEL_ID);
        } else {
            b = new Notification.Builder(this);
        }
        return b.setSmallIcon(R.drawable.ic_note)
                .setContentTitle("DesktopCat")
                .setContentText("Котик слушает музыку и танцует в такт")
                .setOngoing(true)
                .build();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null || ACTION_STOP.equals(intent.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        // На Android 14+ startForeground обязан идти до getMediaProjection
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIF_ID, buildNotification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } else {
            startForeground(NOTIF_ID, buildNotification());
        }

        if (Build.VERSION.SDK_INT < 29) {
            stopSelf();
            return START_NOT_STICKY;
        }

        int resultCode = intent.getIntExtra(EXTRA_RESULT_CODE, 0);
        Intent resultData = intent.getParcelableExtra(EXTRA_RESULT_DATA);
        if (resultData == null) {
            stopSelf();
            return START_NOT_STICKY;
        }

        stopCapture();
        MediaProjectionManager mpm = getSystemService(MediaProjectionManager.class);
        if (mpm == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        MediaProjection mp;
        try {
            mp = mpm.getMediaProjection(resultCode, resultData);
        } catch (RuntimeException e) {
            mp = null;
        }
        if (mp == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        final MediaProjection activeProjection = mp;
        projection = activeProjection;
        activeProjection.registerCallback(new MediaProjection.Callback() {
            @Override
            public void onStop() {
                // Не останавливаем сервис, если это старая проекция при перезапуске
                if (projection == null || projection == activeProjection) {
                    stopSelf();
                }
            }
        }, new Handler(Looper.getMainLooper()));

        if (!startCapture()) {
            stopSelf();
            return START_NOT_STICKY;
        }
        running = true;
        return START_NOT_STICKY;
    }

    private boolean startCapture() {
        try {
            AudioPlaybackCaptureConfiguration cfg = new AudioPlaybackCaptureConfiguration.Builder(projection)
                    .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
                    .addMatchingUsage(AudioAttributes.USAGE_GAME)
                    .addMatchingUsage(AudioAttributes.USAGE_UNKNOWN)
                    .build();
            AudioFormat fmt = new AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                    .build();
            int minBuf = AudioRecord.getMinBufferSize(SAMPLE_RATE,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            int bufBytes = Math.max(minBuf, 4096) * 2;
            AudioRecord rec = new AudioRecord.Builder()
                    .setAudioFormat(fmt)
                    .setBufferSizeInBytes(bufBytes)
                    .setAudioPlaybackCaptureConfig(cfg)
                    .build();
            if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
                rec.release();
                return false;
            }
            rec.startRecording();
            if (rec.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING) {
                rec.release();
                return false;
            }
            record = rec;
            stopRequested = false;
            BeatBus.beatId = 0;
            BeatBus.lastBeat = -100.0;
            BeatBus.bpm = 0.0;
            BeatBus.strength = 0.0;
            BeatBus.level = 0.0;
            BeatBus.listening = true;
            worker = new Thread(new Runnable() {
                @Override
                public void run() {
                    captureLoop();
                }
            }, "DesktopCatMusic");
            worker.start();
            return true;
        } catch (RuntimeException e) {
            stopCapture();
            return false;
        }
    }

    private void captureLoop() {
        BeatDetector detector = new BeatDetector(SAMPLE_RATE);
        short[] buf = new short[1024];
        int beatId = 0;
        AudioRecord rec = record;
        while (!stopRequested && rec != null) {
            int n;
            try {
                n = rec.read(buf, 0, buf.length);
            } catch (RuntimeException e) {
                break;
            }
            if (n <= 0) {
                if (n < 0) break;
                continue;
            }
            double now = System.nanoTime() / 1e9;
            if (detector.process(buf, n, now)) beatId++;
            BeatBus.beatId = beatId;
            BeatBus.lastBeat = detector.getLastBeat();
            BeatBus.bpm = detector.getBpm();
            BeatBus.strength = detector.getStrength();
            BeatBus.level = detector.getLevel();
        }
        BeatBus.listening = false;
    }

    private void stopCapture() {
        stopRequested = true;
        AudioRecord rec = record;
        record = null;
        if (rec != null) {
            try {
                if (rec.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) rec.stop();
            } catch (RuntimeException ignored) {
            }
            try {
                rec.release();
            } catch (RuntimeException ignored) {
            }
        }
        Thread th = worker;
        worker = null;
        if (th != null && th != Thread.currentThread()) {
            try {
                th.join(700);
            } catch (InterruptedException ignored) {
            }
        }
        MediaProjection mp = projection;
        projection = null;
        if (mp != null) {
            try {
                mp.stop();
            } catch (RuntimeException ignored) {
            }
        }
        BeatBus.beatId = 0;
        BeatBus.lastBeat = -100.0;
        BeatBus.bpm = 0.0;
        BeatBus.strength = 0.0;
        BeatBus.level = 0.0;
        BeatBus.listening = false;
    }

    @Override
    public void onDestroy() {
        running = false;
        stopCapture();
        if (Build.VERSION.SDK_INT >= 24) {
            stopForeground(STOP_FOREGROUND_REMOVE);
        } else {
            stopForeground(true);
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
