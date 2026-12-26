package local.let.island;

/** Persist ARGB values rather than positions so swatches can be reordered. */
final class Palette {
    static final String SURFACE = "surface", ACCENT = "accent", MONO = "monoArtwork";
    static final int AUTO = 0;
    static final int[] SURFACES = {0xff000000, 0xff232325, 0xff424242, 0xff333d4a, 0xff413734};
    static final int[] ACCENTS = {0xffffffff, 0xffd2d2d2, 0xffb8daff, 0xffcfc0ff, AUTO};

    static int selected(int[] colors, int saved) {
        for (int color : colors) if (color == saved) return color;
        return colors[0];
    }

    static int accent(int choice, int eventColor) {
        return choice == AUTO ? eventColor : choice;
    }
}
