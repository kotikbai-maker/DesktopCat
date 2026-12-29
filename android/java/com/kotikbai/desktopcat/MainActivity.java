package com.kotikbai.desktopcat;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.Toast;

/** Полноэкранный котик для планшетов: один View рисует и обрабатывает касания. */
public class MainActivity extends Activity {

    private static final int REQ_RECORD_AUDIO = 501;
    private static final int REQ_PROJECTION = 502;

    private CatView catView;
    private SoundBank sound;
    private SharedPreferences prefs;
    private boolean danceRequestInFlight = false;
    private boolean serviceStartPending = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        prefs = getSharedPreferences("desktopcat", MODE_PRIVATE);
        sound = new SoundBank(this);
        catView = new CatView(this, sound, prefs);
        setContentView(catView);
        // Скрывать системные панели можно только после того, как окно получило decor
        catView.post(new Runnable() {
            @Override
            public void run() {
                hideSystemBars();
            }
        });

        if (savedInstanceState == null) {
            catView.postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (prefs.getBoolean("dance", false) && !MusicService.isRunning()) {
                        requestDanceEnabled(true);
                    }
                }
            }, 700);
        }
    }

    private void hideSystemBars() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController ctrl = getWindow().getInsetsController();
            if (ctrl != null) {
                ctrl.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                ctrl.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            View decor = getWindow().getDecorView();
            decor.setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        }
    }

    // ------------------------------------------------------------ танец под музыку

    /** Включить/выключить танец. При включении спрашивает доступ к звуку системы. */
    public void requestDanceEnabled(boolean want) {
        if (!want) {
            danceRequestInFlight = false;
            serviceStartPending = false;
            stopService(new Intent(this, MusicService.class));
            BeatBus.reset();
            prefs.edit().putBoolean("dance", false).apply();
            if (catView != null) catView.setDanceWanted(false);
            return;
        }
        if (MusicService.isRunning()) {
            prefs.edit().putBoolean("dance", true).apply();
            if (catView != null) catView.setDanceWanted(true);
            return;
        }
        if (Build.VERSION.SDK_INT < 29) {
            Toast.makeText(this, "Танец под музыку работает на Android 10 и новее", Toast.LENGTH_LONG).show();
            prefs.edit().putBoolean("dance", false).apply();
            if (catView != null) catView.setDanceWanted(false);
            return;
        }
        if (danceRequestInFlight) return;
        danceRequestInFlight = true;
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_RECORD_AUDIO);
        } else {
            launchProjectionConsent();
        }
    }

    private void launchProjectionConsent() {
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(MEDIA_PROJECTION_SERVICE);
        if (mpm == null) {
            failDanceRequest();
            return;
        }
        try {
            startActivityForResult(mpm.createScreenCaptureIntent(), REQ_PROJECTION);
        } catch (RuntimeException e) {
            failDanceRequest();
        }
    }

    private void failDanceRequest() {
        danceRequestInFlight = false;
        prefs.edit().putBoolean("dance", false).apply();
        if (catView != null) catView.setDanceWanted(false);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQ_RECORD_AUDIO) return;
        if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            launchProjectionConsent();
        } else {
            failDanceRequest();
            Toast.makeText(this, "Без доступа к звуку котик не услышит музыку", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == REQ_PROJECTION) {
            danceRequestInFlight = false;
            if (resultCode == RESULT_OK && data != null) {
                Intent svc = new Intent(this, MusicService.class);
                svc.setAction(MusicService.ACTION_START);
                svc.putExtra(MusicService.EXTRA_RESULT_CODE, resultCode);
                svc.putExtra(MusicService.EXTRA_RESULT_DATA, data);
                try {
                    if (Build.VERSION.SDK_INT >= 26) {
                        startForegroundService(svc);
                    } else {
                        startService(svc);
                    }
                } catch (RuntimeException e) {
                    failDanceRequest();
                    return;
                }
                serviceStartPending = true;
                catView.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        serviceStartPending = false;
                    }
                }, 1500);
                prefs.edit().putBoolean("dance", true).apply();
                if (catView != null) catView.setDanceWanted(true);
            } else {
                failDanceRequest();
            }
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (catView != null) catView.onActivityResume();
        hideSystemBars();
        // Сервис мог остановиться, пока приложение было свёрнуто — переспрашиваем доступ
        if (!danceRequestInFlight && !serviceStartPending && !MusicService.isRunning()
                && prefs.getBoolean("dance", false)) {
            catView.postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (!danceRequestInFlight && !serviceStartPending && !MusicService.isRunning()
                            && prefs.getBoolean("dance", false)) {
                        requestDanceEnabled(true);
                    }
                }
            }, 600);
        }
    }

    @Override
    protected void onPause() {
        if (catView != null) catView.onActivityPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (catView != null) catView.onActivityDestroy();
        if (isFinishing() && !isChangingConfigurations()) {
            stopService(new Intent(this, MusicService.class));
        }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        // Котик не закрывается случайным свайпом «назад» — уходим в домашний экран
        moveTaskToBack(true);
    }
}
