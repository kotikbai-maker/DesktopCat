package com.kotikbai.desktopcat;

/** Потокобезопасный мостик «сервис захвата звука -> View котика». */
public final class BeatBus {
    public static volatile int beatId = 0;
    public static volatile double lastBeat = -100.0;
    public static volatile double bpm = 0.0;
    public static volatile double strength = 0.0;
    public static volatile double level = 0.0;
    public static volatile boolean listening = false;

    private BeatBus() {}

    public static void reset() {
        beatId = 0;
        lastBeat = -100.0;
        bpm = 0.0;
        strength = 0.0;
        level = 0.0;
        listening = false;
    }
}
