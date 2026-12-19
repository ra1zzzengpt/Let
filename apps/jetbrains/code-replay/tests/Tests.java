import dev.let.shared.Git;
import dev.let.replay.Changes;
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
            var picker = new dev.let.replay.CommitList();
            picker.load(history);
            picker.setValueAt(true, 0, 0);
            picker.filter("ONE");
            assert picker.hiddenCount() == 1 && picker.getRowCount() == 1;
            picker.addVisible(3);
            assert picker.selection().equals(history.reversed());
            picker.filter(history.getFirst().shortId());
            assert picker.getRowCount() == 1;
            picker.clear();
            assert picker.selection().isEmpty();
            assert history.get(0).subject().equals("two");
            assert Git.read(dir, "cat-file", "blob", history.get(1).hash() + ":./" + file).equals("one");
            var fileScenes = Changes.scenes(dir, file, history.reversed());
            assert fileScenes.size() == 2;
            assert fileScenes.get(0).edits().getFirst().added().strip().equals("one") : fileScenes;
            assert fileScenes.get(1).edits().getFirst().added().strip().equals("two") : fileScenes;
            var projectScenes = Changes.scenes(root, null, history.reversed());
            assert projectScenes.get(1).title().contains(file);
            assert projectScenes.get(1).edits().getFirst().removed().strip().equals("one");
            assert Files.readString(dir.resolve(file)).equals("two");
            MovieTest.run(root);
            ProjectTest.run(root);
            PatchTest.run();
        } finally {
            try (var paths = Files.walk(root)) { for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(p); }
        }
    }
}
