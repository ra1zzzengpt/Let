import dev.let.shared.Git;
import java.nio.file.*;
import java.util.Comparator;
public class Tests {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("replay");
        try {
            Git.read(root, "init", "-q");
            Path dir = Files.createDirectory(root.resolve("sub"));
            String file = "demo [?].txt";
            for (String line : new String[]{"one", "two"}) {
                Files.writeString(dir.resolve(file), line);
                Git.read(root, "add", ".");
                Git.read(root, "-c", "user.name=Tester", "-c", "user.email=test@example.org", "-c", "commit.gpgSign=false",
                        "-c", "core.hooksPath=/dev/null", "commit", "-qm", line);
            }
            var history = Git.history(dir, file);
            assert history.size() == 2;
            assert history.get(0).subject().equals("two");
            assert Git.read(dir, "cat-file", "blob", history.get(1).hash() + ":./" + file).equals("one");
            assert Files.readString(dir.resolve(file)).equals("two");
        } finally {
            try (var paths = Files.walk(root)) { for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(p); }
        }
    }
}
