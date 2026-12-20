package dev.let.icons;

import com.intellij.openapi.util.IconLoader;
import java.awt.image.BufferedImage;
import javax.swing.Icon;

public final class IconTests {
    private static BufferedImage render(Icon icon) {
        var result = new BufferedImage(icon.getIconWidth(), icon.getIconHeight(), BufferedImage.TYPE_INT_ARGB);
        var g = result.createGraphics();
        try { icon.paintIcon(null, g, 0, 0); } finally { g.dispose(); }
        return result;
    }
    public static void run() {
        var filter = new LetIcons.Monochrome();
        for (int alpha = 0; alpha <= 255; alpha++) {
            int gray = (alpha << 24) | (255-alpha) * 0x010101;
            assert filter.filterRGB(0, 0, gray) == gray;
            int rgb = filter.filterRGB(0, 0, (alpha << 24) | 0x73bcff);
            assert (rgb >>> 24) == alpha;
            assert (rgb & 0xffffff) == 0xb1b1b1 : Integer.toHexString(rgb);
            assert filter.filterRGB(0, 0, rgb) == rgb;
        }
        // Headless AllIcons may be a placeholder until IDE startup. Load SDK assets directly.
        IconLoader.activate();
        for (String suffix : new String[]{".svg", "_dark.svg"}) {
            int changed = 0;
            for (String name : new String[]{"fileTypes/cpp", "fileTypes/java", "nodes/folder"}) {
                String path = "/expui/" + name + suffix;
                Icon source = IconLoader.getIcon(path, IconTests.class);
                var original = render(source);
                var mono = render(LetIcons.monochrome(source));
                assert original.getWidth() == mono.getWidth() && original.getHeight() == mono.getHeight();
                int visible = 0;
                for (int y = 0; y < mono.getHeight(); y++) for (int x = 0; x < mono.getWidth(); x++) {
                    int a = original.getRGB(x,y), b = mono.getRGB(x,y);
                    assert (a >>> 24) == (b >>> 24) : path + " alpha changed at " + x + "," + y;
                    assert (b & 0xffffff) == (b & 255)*0x010101;
                    if ((a >>> 24) != 0) {
                        visible++;
                        if (a != b) changed++;
                    }
                }
                assert visible > 0 : "No icon rendered: " + path;
            }
            assert changed > 0 : "No colored pixels in the SDK fixtures: " + suffix;
        }
    }
}
