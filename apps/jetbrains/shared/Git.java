package dev.let.shared;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.*;

/** Read bounded local Git output. Never checks out revisions or invokes a shell. */
public final class Git {
    private Git() {}
    public record Commit(String hash, String date, String author, String subject) {
        public String shortId() { return hash.substring(0, 8); }
        @Override public String toString() { return shortId() + "   " + date + "   " + subject; }
    }

    public static String read(Path dir, String... args) throws IOException, InterruptedException {
        var cmd = new ArrayList<>(List.of("git", "--no-pager", "--no-optional-locks", "--literal-pathspecs",
                "-c", "color.ui=false", "-c", "log.showSignature=false"));
        cmd.addAll(List.of(args));
        var builder = new ProcessBuilder(cmd).directory(dir.toFile()).redirectError(ProcessBuilder.Redirect.DISCARD);
        builder.environment().put("GIT_NO_LAZY_FETCH", "1");
        builder.environment().put("GIT_TERMINAL_PROMPT", "0");
        Process process = builder.start();
        try (InputStream input = process.getInputStream()) {
            var bytes = CompletableFuture.supplyAsync(() -> {
                try { return input.readNBytes(512 * 1024 + 1); }
                catch (IOException e) { throw new UncheckedIOException(e); }
            });
            byte[] result = bytes.get(10, TimeUnit.SECONDS);
            if (result.length > 512 * 1024) throw new IOException("Output exceeds 512 KiB. Choose a smaller change.");
            if (!process.waitFor(2, TimeUnit.SECONDS) || process.exitValue() != 0)
                throw new IOException("Git could not read this history. Check the repository and revision.");
            return new String(result, StandardCharsets.UTF_8);
        } catch (ExecutionException | TimeoutException error) {
            throw new IOException("Local Git command failed or timed out.", error);
        } finally {
            process.destroyForcibly();
        }
    }

    public static List<Commit> history(Path dir, String file) throws IOException, InterruptedException {
        var args = new ArrayList<>(List.of("log", "-100", "--no-merges", "-z", "--format=%H%x00%as%x00%an%x00%s", "--"));
        if (file != null) args.add(file);
        String[] parts = read(dir, args.toArray(String[]::new)).split("\0", -1);
        var commits = new ArrayList<Commit>();
        for (int i = 0; i + 3 < parts.length; i += 4) {
            if (!parts[i].matches("[0-9a-f]{40,64}")) throw new IOException("Unexpected Git history format.");
            commits.add(new Commit(parts[i], parts[i + 1], parts[i + 2], parts[i + 3]));
        }
        if (commits.isEmpty()) throw new IOException("No local commits found for this selection.");
        return commits;
    }
}
