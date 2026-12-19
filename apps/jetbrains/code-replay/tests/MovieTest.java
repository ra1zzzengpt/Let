import dev.let.replay.Mp4;
import dev.let.replay.TypingMovie;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.*;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CancellationException;

public class MovieTest {
    public static void run(Path root) throws Exception {
        var scenes = List.of(new TypingMovie.Scene("a.java", "Demo", "int answer = 42; // Пример ☕"),
                new TypingMovie.Scene("b.java", "Scene 2", "return answer;"));
        var movie = new TypingMovie(scenes, 30, TypingMovie.Style.Sage);
        assert movie.seconds() > new TypingMovie(scenes, 60, TypingMovie.Style.Sage).seconds();
        assert movie.frames() == (int) Math.ceil(movie.seconds() * TypingMovie.FPS);
        var image = new BufferedImage(1280, 720, BufferedImage.TYPE_3BYTE_BGR);
        movie.paint(image, 14);
        int[] first = image.getRGB(190, 145, 470, 34, null, 0, 470);
        movie.paint(image, 60);
        assert !Arrays.equals(first, image.getRGB(190, 145, 470, 34, null, 0, 470));
        movie.paint(image, 14);
        assert Arrays.equals(first, image.getRGB(190, 145, 470, 34, null, 0, 470));
        for (var style : TypingMovie.Style.values()) {
            var longMovie = new TypingMovie(List.of(new TypingMovie.Scene("code", "",
                    "\t\"Привет! 🌎\"\n".repeat(32) + "x".repeat(450))), 60, style);
            longMovie.paint(image, longMovie.frames() - 1);
        }
        try {
            new TypingMovie(List.of(new TypingMovie.Scene("x", "", "x".repeat(10001))), 30, TypingMovie.Style.Ember);
            throw new AssertionError("accepted oversized input");
        } catch (IllegalArgumentException expected) { }
        if (System.getenv("LET_TEST_VIDEO") == null) return;
        Path target = root.resolve("test movie.mp4");
        var encoder = new Mp4();
        Files.writeString(target, "previous export");
        try {
            encoder.encode(movie, target, 1280, p -> encoder.cancel());
            throw new AssertionError("unexpected success");
        } catch (CancellationException | IOException expected) {
            assert Files.readString(target).equals("previous export");
            try (var files = Files.list(root)) { assert files.noneMatch(f -> f.getFileName().toString().startsWith(".let-replay-")); }
        }
        new Mp4().encode(movie, target, 1280, p -> {});
        Process probe = new ProcessBuilder("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=codec_name,width,height,avg_frame_rate,nb_frames", "-of", "csv=p=0", target.toString()).start();
        String info = new String(probe.getInputStream().readAllBytes()).strip();
        assert probe.waitFor() == 0;
        assert info.equals("h264,1280,720,30/1," + movie.frames()) : info;
    }
}
