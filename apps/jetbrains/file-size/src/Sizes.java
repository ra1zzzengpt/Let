package dev.let.size;

import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.function.BooleanSupplier;

/** One postorder walk for all folders. Never publish partial or interrupted totals. */
public final class Sizes {
    private Sizes() {}
    public static String format(long bytes) {
        double value = bytes;
        String[] units = {"B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB"};
        int i = 0;
        while (value >= 1024 && i < units.length-1) { value /= 1024; i++; }
        return i == 0 ? bytes + " B" : String.format(Locale.ROOT, "%.1f %s", value, units[i]);
    }
    public static Map<Path,Long> folders(Path root, BooleanSupplier cancel) throws IOException {
        Map<Path,Long> result = new HashMap<>();
        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            private int visited;
            private void check() throws IOException {
                if (++visited > 100_000 || cancel.getAsBoolean()) throw new IOException("Folder scan stopped");
            }
            @Override public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) throws IOException {
                check();
                result.put(dir, 0L);
                return FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) throws IOException {
                check();
                if (attrs.isRegularFile()) result.merge(file.getParent(), attrs.size(), Long::sum);
                return FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult postVisitDirectory(Path dir, IOException failure) throws IOException {
                if (failure != null) throw failure;
                if (!dir.equals(root)) result.merge(dir.getParent(), result.get(dir), Long::sum);
                return FileVisitResult.CONTINUE;
            }
        });
        return result;
    }
}
