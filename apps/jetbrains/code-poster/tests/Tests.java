import dev.let.shared.Sources;
import dev.let.poster.Poster;
import java.util.List;

public final class Tests {
    public static void main(String[] args) {
        var file = new Sources.File("app.rs", "src/app.rs", "fn main() {\n  let x = 3;\n}\n");
        var poster = new Poster("A very long title".repeat(8), List.of(file));
        for (var palette : Poster.Palette.values()) {
            var image = poster.render(palette, () -> {});
            assert image.getWidth() == 2400 && image.getHeight() == 3200;
            int count = 0;
            for (int y=740; y<880; y++) for (int x=110; x<800; x++)
                if (image.getRGB(x,y) != image.getRGB(0,0)) count++;
            assert count > 100;
        }
    }
}
