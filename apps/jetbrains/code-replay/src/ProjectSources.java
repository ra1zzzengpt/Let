package dev.let.replay;

import dev.let.shared.Sources;
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

public final class ProjectSources {
    private ProjectSources() {}
    public record Snapshot(List<TypingMovie.Scene> scenes, int skipped) {}

    public static Snapshot collect(Path root, Consumer<Path> progress) throws IOException {
        var data = Sources.collect(root, progress);
        return new Snapshot(data.files().stream()
                .map(f -> new TypingMovie.Scene(f.name(), f.path(), f.code())).toList(), data.skipped());
    }
}
