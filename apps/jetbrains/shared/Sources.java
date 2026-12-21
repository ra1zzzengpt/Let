package dev.let.shared;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.function.Consumer;

/** Snapshot saved project sources once, so preview and export cannot silently diverge. */
public final class Sources {
    private Sources() {}
    private static final Set<String> IGNORED = Set.of("node_modules", "vendor", "venv", "__pycache__",
            "target", "dist", "build", "out", "bin", "obj", "coverage", "generated", "generated-sources",
            "cmakefiles", "signing", "secrets", "__snapshots__", "pods", "deriveddata", "dependencies");
    private static final Set<String> SPECIAL = Set.of("dockerfile", "makefile", "cmakelists.txt", "jenkinsfile",
            "gemfile", "rakefile", "justfile", "procfile", "build", "workspace", "meson.build");
    private static final Set<String> TYPES = Set.of(("c cc cpp cxx h hpp hh hxx inl ipp m mm swift rs zig go java " +
            "kt kts groovy gradle scala clj cljs dart cs fs fsx vb py pyi pyw rb php pl pm r lua jl nim " +
            "js jsx mjs cjs ts tsx mts cts vue svelte astro html htm css scss sass less xml xaml qml " +
            "json jsonc yaml yml toml ini cfg sql graphql proto tf cmake bazel bzl nix sh zsh bash fish ps1 bat cmd " +
            "ex exs erl hrl hs ml mli lisp asm s glsl wgsl vert frag gd sol md mdx rst tex txt mod").split(" "));
    private static final int FILE_LIMIT = 1024 * 1024;
    private static final long SNAPSHOT_LIMIT = 32L * 1024 * 1024;

    public record File(String name, String path, String code) {}
    public record Snapshot(List<File> files, int skipped) {}

    private static boolean source(String name) {
        if (name.startsWith(".") || name.endsWith(".min.js") || name.endsWith(".min.css") ||
                name.endsWith("-lock.json") || name.equals("local.properties") || name.contains("credentials") ||
                name.contains("secret") || name.contains("password") || name.contains("private_key")) return false;
        int dot = name.lastIndexOf('.');
        return SPECIAL.contains(name) || dot > 0 && TYPES.contains(name.substring(dot + 1));
    }

    // Natural ordering compares numeric runs without integer conversion, e.g. part2 before part10.
    public static int compare(String a, String b) {
        int i = 0, j = 0;
        while (i < a.length() && j < b.length()) {
            char x = a.charAt(i), y = b.charAt(j);
            if (Character.isDigit(x) && Character.isDigit(y)) {
                int p = i, q = j;
                while (i < a.length() && Character.isDigit(a.charAt(i))) i++;
                while (j < b.length() && Character.isDigit(b.charAt(j))) j++;
                while (p < i - 1 && a.charAt(p) == '0') p++;
                while (q < j - 1 && b.charAt(q) == '0') q++;
                int cmp = Integer.compare(i - p, j - q);
                if (cmp == 0) cmp = a.substring(p, i).compareTo(b.substring(q, j));
                if (cmp != 0) return cmp;
            } else {
                int cmp = Character.compare(Character.toLowerCase(x), Character.toLowerCase(y));
                if (cmp != 0) return cmp;
                i++; j++;
            }
        }
        int cmp = Integer.compare(a.length() - i, b.length() - j);
        return cmp != 0 ? cmp : a.compareTo(b);
    }

    public static Snapshot collect(Path root, Consumer<Path> progress) throws IOException {
        var files = new ArrayList<File>();
        int skipped = scan(root, progress, SNAPSHOT_LIMIT, files::add);
        files.sort(Comparator.comparing(File::path, Sources::compare));
        return new Snapshot(List.copyOf(files), skipped);
    }

    /** Stream one source at a time for indexers that discard the full text. */
    public static int scan(Path root, Consumer<Path> progress, long budget, Consumer<File> accept) throws IOException {
        class Scan extends SimpleFileVisitor<Path> {
            int skipped;
            long total;
            @Override public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes attrs) {
                progress.accept(dir);
                if (dir.equals(root)) return FileVisitResult.CONTINUE;
                String name = dir.getFileName().toString().toLowerCase(Locale.ROOT);
                return name.startsWith(".") || name.startsWith("cmake-build-") || IGNORED.contains(name)
                        ? FileVisitResult.SKIP_SUBTREE : FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) throws IOException {
                progress.accept(file);
                String name = file.getFileName().toString();
                if (!attrs.isRegularFile() || !source(name.toLowerCase(Locale.ROOT))) return FileVisitResult.CONTINUE;
                if (attrs.size() > FILE_LIMIT) { skipped++; return FileVisitResult.CONTINUE; }
                byte[] bytes;
                String code;
                try (var input = Files.newInputStream(file, LinkOption.NOFOLLOW_LINKS)) {
                    bytes = input.readNBytes(FILE_LIMIT + 1);
                    code = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
                } catch (IOException error) {
                    skipped++;
                    return FileVisitResult.CONTINUE;
                }
                if (code.startsWith("\ufeff")) code = code.substring(1);
                if (bytes.length > FILE_LIMIT || code.indexOf('\0') >= 0 || code.isBlank()) {
                    skipped++;
                    return FileVisitResult.CONTINUE;
                }
                total += bytes.length;
                if (total > budget) {
                    if (budget == SNAPSHOT_LIMIT) throw new IOException("Over 32 MiB of project sources. Open a smaller project.");
                    throw new IOException("Source scan limit exceeded. Choose a smaller directory.");
                }
                String path = root.relativize(file).toString().replace(file.getFileSystem().getSeparator(), "/");
                accept.accept(new File(name, path, code));
                return FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult visitFileFailed(Path file, IOException error) throws IOException {
                if (file.equals(root)) throw error;
                skipped++;
                return FileVisitResult.CONTINUE;
            }
        }
        var scan = new Scan();
        Files.walkFileTree(root, scan); // no FOLLOW_LINKS
        return scan.skipped;
    }
}
