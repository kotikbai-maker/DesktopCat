package com.kotikbai.desktopcat;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;

/** Полноэкранный котик для планшетов: один View рисует и обрабатывает касания. */
public class MainActivity extends Activity {

    private CatView catView;
    private SoundBank sound;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        SharedPreferences prefs = getSharedPreferences("desktopcat", MODE_PRIVATE);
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
    }

    @Override
    protected void onPause() {
        if (catView != null) catView.onActivityPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (catView != null) catView.onActivityDestroy();
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        // Котик не закрывается случайным свайпом «назад» — уходим в домашний экран
        moveTaskToBack(true);
    }
}
