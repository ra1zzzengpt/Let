import dev.let.screenshot.Snippet;
import java.awt.Color;
import java.util.List;
public class Tests {
    public static void main(String[] args) {
        var im = Snippet.paint("let x = 3;\n\t// пример", "file.rs", "Monospaced", Color.BLACK, Color.WHITE,
                List.of(new Snippet.Span(0, 3, Color.RED)), 4);
        assert im.getWidth() >= 480;
        boolean red = false;
        for (int y=80; y<120; y++) for (int x=60; x<125; x++) red |= im.getRGB(x,y) == Color.RED.getRGB();
        assert red;
        try {
            Snippet.paint("a\n".repeat(101), "", "Monospaced", Color.BLACK, Color.WHITE, List.of(), 4);
            throw new AssertionError();
        } catch (IllegalArgumentException expected) { }
    }
}
