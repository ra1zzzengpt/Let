import dev.let.replay.Changes;
import dev.let.replay.TypingMovie;
import dev.let.shared.Git;
import java.awt.image.BufferedImage;
import java.util.Arrays;
import java.util.List;

public class PatchTest {
    private static final String DIFF = """
            diff --git a/code.ts b/code.ts
            --- a/code.ts
            +++ b/code.ts
            @@ -2,5 +2,6 @@ greet
             function greet() {
            -  return 'old';
            +  const name = 'Let';
            +  return name;
             }
            ---literal
            +++literal
             // end
            @@ -20 +21 @@
            -x
            +y
            diff --git a/gone.rs b/gone.rs
            --- a/gone.rs
            +++ /dev/null
            @@ -1 +0,0 @@
            -fn gone() {}
            \\ No newline at end of file
            diff --git a/new.py b/new.py
            --- /dev/null
            +++ b/new.py
            @@ -0,0 +1 @@
            +print('Привет 👋')
            diff --git a/asset.bin b/asset.bin
            Binary files differ
            """;

    public static void run() {
        var commit = new Git.Commit("abcdef123456", "2026-12-19", "Demo", "Change greeting");
        var files = Changes.parse(DIFF, commit);
        assert files.size() == 3 : files;
        assert files.stream().map(TypingMovie.Scene::title).toList().equals(List.of("code.ts", "gone.rs", "new.py"));
        var edits = files.getFirst().edits();
        assert edits.size() == 3;
        assert edits.getFirst().number() == 3;
        assert edits.getFirst().before().equals(List.of("function greet() {"));
        assert edits.getFirst().after().equals(List.of("}", "--literal", "// end"));
        assert edits.get(1).added().equals("++literal\n");
        assert edits.get(1).before().equals(List.of("  const name = 'Let';", "  return name;", "}"));
        assert edits.get(2).number() == 21;
        assert files.get(1).edits().getFirst().added().isEmpty();
        assert files.get(2).edits().getFirst().removed().isEmpty();
        var image = new BufferedImage(1280, 720, BufferedImage.TYPE_INT_RGB);
        for (int speed : List.of(40, 1000, 3000, 5000)) {
            var movie = TypingMovie.changes(files, speed, TypingMovie.Style.Ember, 0);
            var erase = movie.stepAt(0);
            assert erase.deleting() && erase.fraction(0) == 1;
            assert Math.abs(erase.fraction(erase.start() + erase.span() / 2) - .5) < .001;
            assert erase.fraction(erase.start() + erase.span() + .01) == 0;
            movie.paint(image, 0);
            int[] old = image.getRGB(180, 181, 310, 29, null, 0, 310);
            int empty = (int) Math.ceil((erase.start() + erase.span()) * TypingMovie.FPS);
            movie.paint(image, empty);
            assert !Arrays.equals(old, image.getRGB(180, 181, 310, 29, null, 0, 310));
            var insert = movie.stepAt(empty + 3);
            assert !insert.deleting() && insert.fraction(insert.start()) == 0;
            assert insert.fraction(insert.start() + insert.span() + .01) == 1;
            assert movie.stepAt(movie.sceneFrame(1)).deleting();
            assert !movie.stepAt(movie.sceneFrame(2)).deleting();
            movie.paint(image, movie.frames() - 1);
            movie.paint(image, 0);
            assert Arrays.equals(old, image.getRGB(180, 181, 310, 29, null, 0, 310));
            for (int ms : TypingMovie.SWITCH_MS) {
                var timed = TypingMovie.changes(files, speed, TypingMovie.Style.Graphite, ms);
                assert timed.frames() >= movie.frames();
                for (int i = 0; i < 3; i++) assert timed.sceneIndex(timed.sceneFrame(i)) == i;
            }
        }
    }
}
