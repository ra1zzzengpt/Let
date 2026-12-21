import dev.let.shared.Sources.File;
import dev.let.map.Atlas;
import java.util.List;

public final class Tests {
    public static void main(String[] args) {
        var files = List.of(new File("app.py", "app.py", "import helpers\nfrom helpers import f"),
                new File("helpers.py", "lib/helpers.py", "def f(): pass"),
                new File("main.cpp", "cpp/main.cpp", "#include \"lib.h\""),
                new File("lib.h", "cpp/lib.h", "int main();"));
        var map = new Atlas("Test", files, () -> {});
        assert map.links.size() == 2 : map.links;
        assert map.dots.getFirst().lines() == 2;
        for (int i = 0; i < files.size(); i++) {
            var d = map.dots.get(i);
            assert map.hit(d.x(), d.y()) == i;
        }
        assert map.hit(0,0) == -1;
        assert map.image().getWidth() == Atlas.WIDTH*2;
        var large = new Atlas("Large", java.util.Collections.nCopies(700, files.getFirst()), () -> {});
        assert large.dots.size() == 700;
        assert large.links.isEmpty();
        dev.let.map.NetworkChecks.run();
    }
}
