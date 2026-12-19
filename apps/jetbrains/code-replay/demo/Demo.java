import dev.let.replay.Mp4;
import dev.let.replay.Changes;
import dev.let.shared.Git;
import dev.let.replay.ProjectSources;
import dev.let.replay.TypingMovie;
import java.nio.file.Path;
import java.util.List;

/** Render the README example with the same renderer shipped in the plugin. */
public class Demo {
    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[1].equals("--changes")) {
            String diff = """
                    diff --git a/palette.ts b/palette.ts
                    --- a/palette.ts
                    +++ b/palette.ts
                    @@ -1,5 +1,6 @@
                     export function palette(dark: boolean) {
                    -  const surface = '#202020';
                    -  const ink = '#eeeeee';
                    -  return { surface, ink };
                    +  const surface = dark ? '#141414' : '#f8f8f8';
                    +  const ink = dark ? '#eeeeee' : '#141414';
                    +  const accent = dark ? '#bce7c4' : '#3d7055';
                    +  return { surface, ink, accent };
                     }
                    diff --git a/render.ts b/render.ts
                    --- a/render.ts
                    +++ b/render.ts
                    @@ -1,4 +1,4 @@
                     function render() {
                    -  const colors = palette(false);
                    +  const colors = palette(system.isDark());
                       draw(colors);
                     }
                    """;
            var scenes = Changes.parse(diff, new Git.Commit("a421ba26", "2026-12-19", "Let", "Adaptive colors"));
            new Mp4().encode(TypingMovie.changes(scenes, 40, TypingMovie.Style.Sage, 400), Path.of(args[0]), 1280, p -> {});
            return;
        }
        if (args.length == 2) {
            var files = ProjectSources.collect(Path.of(args[1]), path -> {});
            var project = TypingMovie.project(files.scenes(), 3000, TypingMovie.Style.Sage, 100);
            System.out.printf("%d files, %d frames at %d chars/s%n", files.scenes().size(), project.frames(), 3000);
            new Mp4().encode(project, Path.of(args[0]), 1280, progress -> {});
            return;
        }
        var scenes = List.of(
            new TypingMovie.Scene("bloom.ts", "01    /    Sketch the petals", """
                // A flower drawn with polar coordinates
                const petals = 8;
                const radius = 72;

                function point(angle: number) {
                  const r = radius + 12 * Math.cos(petals * angle);
                  return {
                    x: r * Math.cos(angle),
                    y: r * Math.sin(angle),
                  };
                }
                """),
            new TypingMovie.Scene("bloom.ts", "02    /    Trace the outline", """
                function draw(ctx: CanvasRenderingContext2D) {
                  ctx.beginPath();
                  for (let i = 0; i <= 360; i++) {
                    const angle = i * Math.PI / 180;
                    const { x, y } = point(angle);
                    ctx.lineTo(x, y);
                  }
                  ctx.closePath();
                  ctx.fillStyle = "#d5bfff";
                  ctx.fill();
                }
                """));
        var movie = new TypingMovie(scenes, 48, TypingMovie.Style.Lavender);
        System.out.printf("%d frames, %.2f seconds%n", movie.frames(), movie.seconds());
        new Mp4().encode(movie, Path.of(args[0]), 1920, progress -> {});
    }
}
