package local.let.island;

public final class PaletteTest {
    private static double channel(int value) {
        double v = (value & 255) / 255.0;
        return v <= 0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);
    }

    private static double luminance(int rgb) {
        return .2126*channel(rgb >> 16) + .7152*channel(rgb >> 8) + .0722*channel(rgb);
    }

    public static void main(String[] args) {
        assert Palette.selected(Palette.SURFACES, 1) == 0xff000000;
        assert Palette.selected(Palette.ACCENTS, 1) == 0xffffffff;
        assert Palette.selected(Palette.SURFACES, 0xff424242) == 0xff424242;
        for (int bg : Palette.SURFACES) {
            for (int choice : Palette.ACCENTS) {
                assert Palette.selected(Palette.ACCENTS, choice) == choice;
                for (int event : new int[]{0xffc3b4ff, 0xffffb365, 0xff71ef98}) {
                    int fg = Palette.accent(choice, event);
                    assert fg == (choice == Palette.AUTO ? event : choice);
                    assert (luminance(fg)+.05) / (luminance(bg)+.05) >= 4.5;
                }
            }
        }
    }
}
