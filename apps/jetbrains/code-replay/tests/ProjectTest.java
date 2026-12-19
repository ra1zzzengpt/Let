import dev.let.replay.Mp4;
import dev.let.replay.ProjectSources;
import dev.let.replay.TypingMovie;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.util.List;
import java.util.concurrent.CancellationException;

public final class ProjectTest {
    public static void run(Path root) throws Exception {
        var example = List.of(new TypingMovie.Scene("Test", "", "x".repeat(800)));
        assert TypingMovie.SPEEDS.size() == 26;
        assert TypingMovie.SPEEDS.getLast() == TypingMovie.MAX_SPEED;
        double previous = Double.POSITIVE_INFINITY;
        for (int speed : TypingMovie.SPEEDS) {
            var movie = new TypingMovie(example, speed, TypingMovie.Style.Sage);
            assert movie.seconds() < previous;
            previous = movie.seconds();
        }
        Path project = Files.createDirectory(root.resolve("project"));
        Path src = Files.createDirectory(project.resolve("src"));
        Files.writeString(src.resolve("part10.kt"), "fun ten() = 10");
        Files.writeString(src.resolve("part2.kt"), "\ufefffun two() = 2");
        Files.writeString(project.resolve("Main.java"), "class Main {}\n");
        Files.writeString(src.resolve("empty.rs"), " \n \t");
        Files.writeString(src.resolve("binary.c"), "x\0y");
        Files.writeString(src.resolve("credentials.json"), "private");
        Files.writeString(src.resolve(".env.py"), "private");
        Files.writeString(project.resolve("unrelated.mp4"), "not code");
        Files.writeString(Files.createDirectory(project.resolve("build")).resolve("ignore.c"), "int a;");
        Files.writeString(Files.createDirectory(project.resolve(".git")).resolve("ignore.c"), "int b;");
        try {
            Files.createSymbolicLink(project.resolve("link"), src);
            Files.createSymbolicLink(project.resolve("copy.java"), project.resolve("Main.java"));
        } catch (FileSystemException | UnsupportedOperationException unsupported) { /* No symlink support. */ }
        var snapshot = ProjectSources.collect(project, path -> {});
        assert snapshot.skipped() == 2;
        var scenes = snapshot.scenes();
        assert scenes.stream().map(TypingMovie.Scene::subtitle).toList().equals(
                List.of("Main.java", "src/part2.kt", "src/part10.kt")) : scenes;
        assert scenes.get(1).code().startsWith("fun");
        Files.writeString(project.resolve("Main.java"), "changed");
        assert scenes.getFirst().code().startsWith("class");
        try {
            ProjectSources.collect(project, path -> { throw new CancellationException(); });
            throw new AssertionError("scan did not cancel");
        } catch (CancellationException expected) { }
        var movie = TypingMovie.project(scenes, TypingMovie.Style.Lavender);
        double expected = scenes.size() * .8 + scenes.stream().mapToInt(s -> s.code().stripTrailing().length()).sum() / 1000.0;
        assert movie.seconds() >= expected && movie.seconds() - expected < scenes.size() / 30.0;
        for (int speed : TypingMovie.PROJECT_SPEEDS) {
            var fast = TypingMovie.project(example, speed, TypingMovie.Style.Sage, 0);
            assert fast.frames() == (int) Math.ceil(800.0 * 30 / speed);
            var cuts = TypingMovie.project(scenes, speed, TypingMovie.Style.Sage, 0);
            assert cuts.frames() == 3;
            for (int i = 0; i < 3; i++) assert cuts.sceneIndex(cuts.sceneFrame(i)) == i;
            assert TypingMovie.project(example, speed, TypingMovie.Style.Ember, 800).frames() == fast.frames() + 24;
        }
        var preview = new BufferedImage(480, 270, BufferedImage.TYPE_INT_RGB);
        for (int i : new int[]{0, 2, 1, 0}) {
            int frame = movie.sceneFrame(i);
            assert movie.sceneIndex(frame) == i;
            movie.paint(preview, frame);
        }
        var large = TypingMovie.project(List.of(new TypingMovie.Scene("large.py", "", "print('hi')\n".repeat(30000)),
                scenes.getLast()), TypingMovie.Style.Sage);
        assert large.seconds() > 300;
        large.paint(preview, large.frames() - 1);
        assert large.sceneIndex(large.frames() - 1) == 1;
        large.paint(preview, large.sceneFrame(1) - 25);
        if (System.getenv("LET_TEST_VIDEO") != null) {
            Path target = root.resolve("project replay.mp4");
            new Mp4().encode(movie, target, 1280, p -> {});
            Process probe = new ProcessBuilder("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                    "stream=nb_frames", "-of", "csv=p=0", target.toString()).start();
            String frames = new String(probe.getInputStream().readAllBytes()).strip();
            assert probe.waitFor() == 0 && Integer.parseInt(frames) == movie.frames() : frames;
        }
    }
}
