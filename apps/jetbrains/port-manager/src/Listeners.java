package dev.let.ports;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;

public final class Listeners {
    public record Row(String protocol, String address, int port, String process, String pid, String directory) {
        public boolean inProject(Path root) { return !directory.isEmpty() && Path.of(directory).startsWith(root); }
    }
    private static final Pattern OWNER = Pattern.compile("\\(\"([^\"]+)\",pid=(\\d+),");

    public static List<Row> parse(String text, java.util.function.Function<String,String> cwd) {
        var rows = new ArrayList<Row>();
        for (String line : text.lines().toList()) {
            String[] fields = line.strip().split("\\s+", 7);
            if (fields.length < 6) continue;
            int colon = fields[4].lastIndexOf(':');
            if (colon < 0) continue;
            int port;
            try { port = Integer.parseInt(fields[4].substring(colon + 1)); }
            catch (NumberFormatException ignored) { continue; }
            String address = fields[4].substring(0, colon);
            var owners = OWNER.matcher(fields.length == 7 ? fields[6] : "");
            var seen = new HashSet<String>();
            while (owners.find()) {
                String pid = owners.group(2);
                if (seen.add(pid)) rows.add(new Row(fields[0], address, port, owners.group(1), pid, cwd.apply(pid)));
            }
            if (seen.isEmpty()) rows.add(new Row(fields[0], address, port, "—", "", ""));
        }
        rows.sort(Comparator.comparingInt(Row::port));
        return rows;
    }

    static List<Row> read() throws Exception {
        Process p = new ProcessBuilder("ss", "-H", "-lntup").redirectError(ProcessBuilder.Redirect.DISCARD).start();
        try (var input = p.getInputStream()) {
            int limit = 2 * 1024 * 1024;
            var output = CompletableFuture.supplyAsync(() -> {
                try { return input.readNBytes(limit + 1); }
                catch (IOException e) { throw new UncheckedIOException(e); }
            });
            byte[] data = output.get(5, TimeUnit.SECONDS);
            if (data.length > limit) throw new IOException("Local socket list exceeds 2 MiB.");
            if (!p.waitFor(1, TimeUnit.SECONDS) || p.exitValue() != 0) throw new IOException("Could not read local sockets.");
            Map<String,String> dirs = new HashMap<>();
            return parse(new String(data, StandardCharsets.UTF_8), pid -> dirs.computeIfAbsent(pid, key -> {
                try { return Files.readSymbolicLink(Path.of("/proc", key, "cwd")).toString(); }
                catch (IOException ignored) { return ""; }
            }));
        } finally { p.destroyForcibly(); }
    }
}
