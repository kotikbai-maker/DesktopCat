package com.kotikbai.desktopcat;

/** Цветовые схемы котика — сгенерировано из palettes.py. */
public final class Palettes {
    public static final class Pal {
        public final String id;
        public final String name;
        public final int body, belly, paw, stripe, outline, feature, whisker;
        public final int earInner, earLeft, earRight, eyeLeft, eyeRight;
        public final int nose, blush, collar, bell, tailColor;
        public final int tailTip, mask, patchLeft, patchRight;
        public final boolean striped, patches;
        Pal(String id, String name, int body, int belly, int paw, int stripe,
            int outline, int feature, int whisker, int earInner, int earLeft, int earRight,
            int eyeLeft, int eyeRight, int nose, int blush, int collar, int bell,
            int tailColor, int tailTip, int mask, int patchLeft, int patchRight,
            boolean striped, boolean patches) {
            this.id = id; this.name = name; this.body = body; this.belly = belly;
            this.paw = paw; this.stripe = stripe; this.outline = outline;
            this.feature = feature; this.whisker = whisker; this.earInner = earInner;
            this.earLeft = earLeft; this.earRight = earRight; this.eyeLeft = eyeLeft;
            this.eyeRight = eyeRight; this.nose = nose; this.blush = blush;
            this.collar = collar; this.bell = bell; this.tailColor = tailColor;
            this.tailTip = tailTip; this.mask = mask; this.patchLeft = patchLeft;
            this.patchRight = patchRight; this.striped = striped; this.patches = patches;
        }
    }

    public static final Pal[] ALL = new Pal[] {
        new Pal("ginger", "Рыжий", 0xFFF2A65A, 0xFFFFE9D2, 0xFFF2A65A, 0xFFC8752E, 0xFF5B3A25, 0xFF5B3A25, 0xFF5B3A25, 0xFFF6A6B6, 0xFFF2A65A, 0xFFF2A65A, 0xFF7BC96F, 0xFF7BC96F, 0xFFE87E90, 0xFFFF8FA3, 0xFFE05656, 0xFFF6C445, 0xFFF2A65A, 0, 0, 0, 0, true, false),
        new Pal("grey", "Серый", 0xFF9AA4B0, 0xFFE8EDF2, 0xFF9AA4B0, 0xFF667280, 0xFF3A414B, 0xFF3A414B, 0xFF3A414B, 0xFFE8A3B5, 0xFF9AA4B0, 0xFF9AA4B0, 0xFFF0B94A, 0xFFF0B94A, 0xFFD9869A, 0xFFFF9DB1, 0xFF4F86D9, 0xFFF6C445, 0xFF9AA4B0, 0, 0, 0, 0, true, false),
        new Pal("black", "Чёрный", 0xFF3B3644, 0xFF4D4758, 0xFF3B3644, 0xFF29252F, 0xFF17141D, 0xFF17141D, 0xFFEFE9F5, 0xFFB77B8E, 0xFF3B3644, 0xFF3B3644, 0xFFF4C84A, 0xFFF4C84A, 0xFFC77E8D, 0xFFD9809A, 0xFFB84A62, 0xFFF6C445, 0xFF3B3644, 0, 0, 0, 0, false, false),
        new Pal("white", "Белый", 0xFFF7F3EC, 0xFFFFFFFF, 0xFFF7F3EC, 0xFFDED4C6, 0xFF6C5C50, 0xFF6C5C50, 0xFF6C5C50, 0xFFF5AFC0, 0xFFF7F3EC, 0xFFF7F3EC, 0xFF6EB8E8, 0xFF6EB8E8, 0xFFED8CA1, 0xFFFFA3B8, 0xFFE98AA8, 0xFFF6C445, 0xFFF7F3EC, 0, 0, 0, 0, false, false),
        new Pal("siamese", "Сиамский", 0xFFF0DFC8, 0xFFFBF1E2, 0xFF6E5140, 0xFF8A6A52, 0xFF4A372C, 0xFF4A372C, 0xFF4A372C, 0xFFE3A6B2, 0xFF6E5140, 0xFF6E5140, 0xFF5FA8E8, 0xFF5FA8E8, 0xFFB77A86, 0xFFE99AA8, 0xFF7A5BB8, 0xFFF6C445, 0xFF6E5140, 0, 0xFF8A6A52, 0, 0, false, false),
        new Pal("calico", "Трёхцветный", 0xFFFBF7F0, 0xFFFFFFFF, 0xFFFBF7F0, 0xFFB9A99A, 0xFF56473D, 0xFF56473D, 0xFF56473D, 0xFFF5AFC0, 0xFFF2A65A, 0xFF403B46, 0xFF7BC96F, 0xFFF0B94A, 0xFFE88A9C, 0xFFFF9DB1, 0xFFE05656, 0xFFF6C445, 0xFFF2A65A, 0xFF403B46, 0, 0xFFF2A65A, 0xFF403B46, false, true),
    };

    public static Pal byId(String id) {
        for (Pal p : ALL) {
            if (p.id.equals(id)) return p;
        }
        return ALL[0];
    }

    public static int withAlpha(int color, int alpha) {
        if (alpha < 0) alpha = 0;
        if (alpha > 255) alpha = 255;
        return (color & 0x00FFFFFF) | (alpha << 24);
    }

    private Palettes() {}
}
