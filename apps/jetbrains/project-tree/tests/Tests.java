import dev.let.tree.Tree;
import java.nio.file.*;
import java.util.Comparator;
public class Tests {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("tree");
        try {
            Files.createDirectories(root.resolve("src/sub"));
            Files.createFile(root.resolve("src/a"));
            Files.createFile(root.resolve(".env.prod"));
            Files.createDirectory(root.resolve(".git"));
            Files.createFile(root.resolve("README"));
            String tree = new Tree(false, () -> false).render(root, 2);
            assert tree.endsWith("├── src/\n│   ├── sub/\n│   └── a\n└── README\n") : tree;
            assert new Tree(true, () -> false).render(root, 1).equals(root.getFileName() + "/\n└── src/\n");
            assert !new Tree(false, () -> true).render(root, 5).contains("src");
        } finally {
            try (var paths = Files.walk(root)) { for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(p); }
        }
    }
}
