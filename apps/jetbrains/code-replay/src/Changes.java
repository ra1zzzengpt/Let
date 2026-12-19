package dev.let.replay;

import dev.let.shared.Git;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.*;

/** A scene is one file in a commit, with ordered edits and unchanged context. */
public final class Changes {
    private static final Pattern HUNK = Pattern.compile("^@@ -[0-9]+(?:,[0-9]+)? \\+(\\d+)(?:,[0-9]+)? @@.*");
    private Changes() {}

    public static List<TypingMovie.Scene> scenes(Path dir, String file, List<Git.Commit> commits)
            throws IOException, InterruptedException {
        List<TypingMovie.Scene> result = new ArrayList<>();
        for (Git.Commit commit : commits) {
            var args = new ArrayList<>(List.of("-c", "core.quotePath=false", "show", "--format=", "--no-ext-diff",
                    "--no-textconv", "--relative", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
                    "--unified=3", commit.hash(), "--"));
            if (file != null) args.add(file);
            result.addAll(parse(Git.read(dir, args.toArray(String[]::new)), commit));
        }
        return result;
    }

    public static List<TypingMovie.Scene> parse(String diff, Git.Commit commit) {
        var scenes = new ArrayList<TypingMovie.Scene>();
        var edits = new ArrayList<TypingMovie.Edit>();
        var lines = new ArrayList<String>();
        String path = "";
        int first = 0;
        // Sentinel flushes the last file even if the patch has no trailing newline.
        for (String line : (diff + "\ndiff --git ").split("\n")) {
            if (line.startsWith("diff --git ") || line.startsWith("@@ ")) {
                appendHunk(lines, first, edits);
                lines.clear();
                if (line.startsWith("diff --git ")) {
                    if (!edits.isEmpty()) scenes.add(new TypingMovie.Scene(path,
                            commit.shortId() + "   /   " + commit.date() + "   /   " + commit.subject(), "", List.copyOf(edits)));
                    edits.clear();
                    path = "";
                    first = 0;
                } else {
                    Matcher match = HUNK.matcher(line);
                    first = match.matches() ? Math.max(1, Integer.parseInt(match.group(1))) : 0;
                }
            } else if (first == 0) {
                if (line.startsWith("--- ") || line.startsWith("+++ ")) {
                    String name = line.substring(4).split("\t", 2)[0];
                    if (!name.equals("/dev/null")) path = name.replaceFirst("^[ab]/", "");
                }
            } else if (!line.isEmpty() && " +-".indexOf(line.charAt(0)) >= 0) {
                lines.add(line.replace("\r", ""));
            }
        }
        return scenes;
    }

    private static void appendHunk(List<String> lines, int number, List<TypingMovie.Edit> edits) {
        var before = new ArrayDeque<String>();
        for (int i = 0; i < lines.size();) {
            if (lines.get(i).startsWith(" ")) {
                remember(before, lines.get(i++).substring(1));
                number++;
                continue;
            }
            int start = number;
            var prefix = List.copyOf(before);
            var old = new StringBuilder();
            var added = new StringBuilder();
            while (i < lines.size() && !lines.get(i).startsWith(" ")) {
                String line = lines.get(i++);
                String text = line.substring(1);
                if (line.startsWith("-")) old.append(text).append('\n');
                else {
                    added.append(text).append('\n');
                    remember(before, text);
                    number++;
                }
            }
            var after = new ArrayList<String>();
            for (int j = i; j < lines.size() && after.size() < 3; j++) {
                if (!lines.get(j).startsWith("+")) after.add(lines.get(j).substring(1));
            }
            edits.add(new TypingMovie.Edit(start, prefix, old.toString(), added.toString(), List.copyOf(after)));
        }
    }

    private static void remember(Deque<String> before, String text) {
        if (before.size() == 3) before.removeFirst();
        before.addLast(text);
    }
}
