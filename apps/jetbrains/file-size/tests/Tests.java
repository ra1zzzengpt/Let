import dev.let.size.Sizes;
import java.nio.file.*;
import java.util.Comparator;

public final class Tests {
    public static void main(String[] args) throws Exception {
        assert Sizes.format(0).equals("0 B");
        assert Sizes.format(1536).equals("1.5 KiB");
        assert Sizes.format(1L << 40).equals("1.0 TiB");
        Path root = Files.createTempDirectory("let-sizes");
        try {
            var child = Files.createDirectory(root.resolve("test"));
            Files.writeString(child.resolve("a"), "hello");
            Files.writeString(root.resolve("b"), "test");
            try { Files.createSymbolicLink(child.resolve("cycle"), root); }
            catch (FileSystemException | UnsupportedOperationException unsupported) { }
            var totals = Sizes.folders(root, () -> false);
            assert totals.get(root) == 9 && totals.get(child) == 5;
            try { Sizes.folders(root, () -> true); throw new AssertionError(); }
            catch (java.io.IOException cancelled) { }
        } finally {
            try (var paths = Files.walk(root)) {
                for (var p : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(p);
            }
        }
    }
}
