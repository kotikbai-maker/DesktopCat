package com.kotikbai.desktopcat;

/**
 * Потоковый детектор бита: низкочастотная энергия (ФНЧ 150 Гц) против средней
 * за последнюю секунду. Тот же принцип, что в beat.py на Windows.
 */
public final class BeatDetector {
    private static final double MIN_BEAT_GAP = 0.17;
    private static final double LEVEL_GATE = 0.0045;
    private static final int HISTORY = 43;      // ~1 секунда блоков по 21 мс
    private static final int MAX_INTERVALS = 10;
    private static final int MAX_BUFFERED = 2048;

    private final double b0, b1, b2, a1, a2;
    private double z1 = 0.0, z2 = 0.0;

    private final double[] history = new double[HISTORY];
    private int histCount = 0;
    private int histPos = 0;

    private final double[] intervals = new double[MAX_INTERVALS];
    private int intCount = 0;
    private int intPos = 0;

    private double level = 0.0;
    private double lastBeat = -100.0;
    private double bpm = 0.0;
    private double strength = 0.0;

    public BeatDetector(int sampleRate) {
        double fs = Math.max(8000.0, (double) sampleRate);
        double f0 = 150.0;
        double w0 = 2.0 * Math.PI * f0 / fs;
        double cos = Math.cos(w0);
        double alpha = Math.sin(w0) / (2.0 * 0.7071);
        double a0 = 1.0 + alpha;
        b0 = ((1.0 - cos) / 2.0) / a0;
        b1 = (1.0 - cos) / a0;
        b2 = b0;
        a1 = (-2.0 * cos) / a0;
        a2 = (1.0 - alpha) / a0;
    }

    /**
     * Обрабатывает блок PCM16 (моно), now — секунды монотонного времени.
     * @return true, если в этом блоке пойман удар.
     */
    public boolean process(short[] data, int count, double now) {
        if (count <= 0) return false;
        int n = Math.min(count, MAX_BUFFERED);
        double sumAll = 0.0;
        double sumBass = 0.0;
        for (int i = 0; i < n; i++) {
            double x = data[i] / 32768.0;
            sumAll += x * x;
            // Прямая форма II транспонированного биквада ФНЧ
            double y = b0 * x + z1;
            z1 = b1 * x - a1 * y + z2;
            z2 = b2 * x - a2 * y;
            sumBass += y * y;
        }
        double rms = Math.sqrt(sumAll / n);
        double a = rms > level ? 0.30 : 0.12;
        level += (rms - level) * a;

        double bass = sumBass / n;
        boolean beat = false;
        if (histCount >= 10 && level > LEVEL_GATE) {
            double mean = 0.0;
            for (int i = 0; i < histCount; i++) mean += history[i];
            mean /= histCount;
            double var = 0.0;
            for (int i = 0; i < histCount; i++) {
                double d = history[i] - mean;
                var += d * d;
            }
            double std = Math.sqrt(var / histCount);
            if (bass > mean * 1.32 + 1e-9 && bass - mean > Math.max(0.35 * std, 1e-7)) {
                if (now - lastBeat >= MIN_BEAT_GAP) {
                    beat = true;
                    if (lastBeat > 0.0) {
                        double dt = now - lastBeat;
                        if (dt >= 0.25 && dt <= 1.0) {
                            intervals[intPos] = dt;
                            intPos = (intPos + 1) % MAX_INTERVALS;
                            if (intCount < MAX_INTERVALS) intCount++;
                        }
                    }
                    double ratio = bass / Math.max(mean, 1e-9);
                    strength = Math.max(0.0, Math.min(1.0, (ratio - 1.0) / 1.6));
                    lastBeat = now;
                    if (intCount >= 3) {
                        double med = medianIntervals();
                        double candidate = 60.0 / med;
                        if (candidate >= 55.0 && candidate <= 190.0) bpm = candidate;
                    }
                }
            }
        }
        history[histPos] = bass;
        histPos = (histPos + 1) % HISTORY;
        if (histCount < HISTORY) histCount++;
        return beat;
    }

    private double medianIntervals() {
        // Копия в scratch-логике: маленький массив, сортируем вставками
        double[] tmp = new double[intCount];
        System.arraycopy(intervals, 0, tmp, 0, intCount);
        for (int i = 1; i < tmp.length; i++) {
            double key = tmp[i];
            int j = i - 1;
            while (j >= 0 && tmp[j] > key) {
                tmp[j + 1] = tmp[j];
                j--;
            }
            tmp[j + 1] = key;
        }
        int m = tmp.length / 2;
        if (tmp.length % 2 == 1) return tmp[m];
        return (tmp[m - 1] + tmp[m]) / 2.0;
    }

    public double getLevel() { return level; }
    public double getBpm() { return bpm; }
    public double getStrength() { return strength; }
    public double getLastBeat() { return lastBeat; }
}
