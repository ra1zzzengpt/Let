package dev.let.replay;

import dev.let.shared.Git;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;

/** Animate only lines actually introduced by each commit, not metadata or removed lines. */
public final class Changes {
    private Changes() {}
    public static List<TypingMovie.Scene> scenes(Path dir, String file, List<Git.Commit> commits)
            throws IOException, InterruptedException {
        List<TypingMovie.Scene> result = new ArrayList<>();
        long chars = 0;
        for (Git.Commit commit : commits) {
            var args = new ArrayList<>(List.of("show", "--format=", "--no-ext-diff", "--no-textconv", "--relative",
                    "--unified=0", commit.hash(), "--"));
            if (file != null) args.add(file);
            var diff = Git.read(dir, args.toArray(String[]::new));
            var lines = new StringBuilder();
            String title = "";
            boolean hunk = false;
            for (String line : diff.split("\n")) {
                if (line.startsWith("diff --git ")) {
                    hunk = false;
                    title = "";
                } else if (!hunk && line.startsWith("+++ ")) {
                    title = line.substring(4).replaceFirst("^b/", "");
                } else if (line.startsWith("@@ ")) {
                    hunk = true;
                    if (!lines.isEmpty()) lines.append('\n');
                } else if (hunk && line.startsWith("+")) {
                    if (!title.isEmpty() && file == null) lines.append("// ").append(title).append('\n');
                    title = "";
                    lines.append(line.substring(1)).append('\n');
                }
            }
            if (lines.toString().isBlank()) continue;
            chars += lines.length();
            if (chars > TypingMovie.MAX_CHARS) throw new IOException("Too many added lines. Select fewer commits or a smaller file.");
            result.add(new TypingMovie.Scene(file == null ? commit.subject() : file,
                    commit.shortId() + "   /   " + commit.date(), lines.toString()));
        }
        return result;
    }
}
