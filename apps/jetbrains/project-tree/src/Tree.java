package dev.let.tree;

import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.function.BooleanSupplier;

public final class Tree {
    private static final Set<String> IGNORED = Set.of(".git", ".hg", ".svn", ".idea", ".gradle", "node_modules",
            "build", "target", "out", "dist", "__pycache__", ".venv", "venv", ".cache", ".next", ".DS_Store");
    private final StringBuilder output = new StringBuilder();
    private final boolean foldersOnly;
    private final BooleanSupplier cancelled;
    private int remaining = 2000;

    public Tree(boolean foldersOnly, BooleanSupplier cancelled) {
        this.foldersOnly = foldersOnly;
        this.cancelled = cancelled;
    }

    public String render(Path root, int depth) throws IOException {
        output.append(name(root)).append("/\n");
        walk(root, "", depth);
        if (remaining <= 0) output.append("… [limit reached]\n");
        return output.toString();
    }

    private static String name(Path path) {
        return Objects.toString(path.getFileName(), "").replace('\n', ' ').replace('\r', ' ').replace('`', 'ˋ');
    }

    private void walk(Path parent, String prefix, int depth) throws IOException {
        if (depth <= 0 || cancelled.getAsBoolean()) return;
        record Entry(Path path, boolean dir) {}
        List<Entry> entries = new ArrayList<>();
        boolean capped = false;
        try (DirectoryStream<Path> paths = Files.newDirectoryStream(parent)) {
            for (Path path : paths) {
                if (cancelled.getAsBoolean()) return;
                String n = name(path);
                if (IGNORED.contains(n) || n.equals(".env") || n.startsWith(".env.")) continue;
                boolean dir = Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS);
                if (foldersOnly && !dir) continue;
                if (entries.size() >= remaining) { capped = true; break; }
                entries.add(new Entry(path, dir));
            }
        } catch (AccessDeniedException denied) {
            output.append(prefix).append("└── [unreadable]\n");
            return;
        }
        entries.sort(Comparator.comparing(Entry::dir).reversed().thenComparing(e -> name(e.path), String.CASE_INSENSITIVE_ORDER));
        for (int i = 0; i < entries.size() && remaining > 0 && !cancelled.getAsBoolean(); i++) {
            Entry entry = entries.get(i);
            boolean last = i == entries.size() - 1;
            output.append(prefix).append(last ? "└── " : "├── ").append(name(entry.path)).append(entry.dir ? "/\n" : "\n");
            remaining--;
            if (entry.dir && remaining > 0) walk(entry.path, prefix + (last ? "    " : "│   "), depth - 1);
        }
        if (capped) remaining = 0;
    }
}
