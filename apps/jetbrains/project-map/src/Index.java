package dev.let.map;

import dev.let.shared.Sources;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.regex.Pattern;

/** Retain short link candidates rather than the contents of the whole repository. */
final class Index {
    private static final Pattern IMPORT = Pattern.compile(
            "^\\s*(?:#\\s*include\\s*[<\"]|(?:pub\\s+)?(?:use|mod|from|import)\\s+|.*?\\b(?:from\\s*|require\\s*\\(\\s*)['\"])([\\w./:-]+)");
    private static final Pattern WIKI = Pattern.compile("\\[\\[([^\\]#|]{1,180})(?:[#|][^\\]]*)?]]");
    record Entry(String path, String name, int lines, Set<String> hints) {}
    private final Map<String,Integer> byPath = new HashMap<>(), byName = new HashMap<>();
    final List<Entry> files;
    int skipped;

    Index(List<Entry> files) {
        this.files = files;
        for (int i=0; i<files.size(); i++) {
            Entry f = files.get(i);
            byPath.put(f.path, i);
            byName.merge(f.name, i, (a,b) -> -1);
            int dot = f.name.lastIndexOf('.');
            if (dot > 0) {
                byPath.merge(f.path.substring(0, f.path.lastIndexOf('.')), i, (a,b) -> -1);
                byName.merge(f.name.substring(0,dot), i, (a,b) -> -1);
            }
        }
    }
    static Entry describe(Sources.File file) {
        var hints = new LinkedHashSet<String>();
        boolean markdown = file.name().endsWith(".md") || file.name().endsWith(".mdx");
        int lines = 0;
        var rows = file.code().lines().iterator();
        while (rows.hasNext()) {
            String line = rows.next(); lines++;
            if (line.length()>512 || hints.size()>=80) continue;
            var match = IMPORT.matcher(line);
            if (match.find()) hints.add(match.group(1));
            if (markdown) {
                match = WIKI.matcher(line);
                while (hints.size()<80 && match.find()) hints.add(match.group(1).strip());
            }
        }
        return new Entry(file.path(), file.name(), lines, hints);
    }
    static Index scan(Path root, Runnable check) throws IOException {
        var entries = new TreeMap<String,Entry>(Sources::compare);
        int[] omitted = {0};
        int skipped = Sources.scan(root, p -> check.run(), 256L*1024*1024, file -> {
            if (entries.size()==Atlas.LIMIT) {
                omitted[0]++;
                if (Sources.compare(file.path(),entries.lastKey())>0) return;
                entries.pollLastEntry();
            }
            entries.put(file.path(), describe(file));
        });
        if (entries.isEmpty()) throw new IOException("No readable UTF-8 sources here.");
        var index = new Index(List.copyOf(entries.values()));
        index.skipped = skipped + omitted[0]; return index;
    }
    int resolve(String from, String key) {
        String dir = from.substring(0,from.lastIndexOf('/')+1);
        try {
            String local = Path.of(dir+key).normalize().toString().replace('\\','/');
            int id = byPath.getOrDefault(local,-1);
            if (id>=0) return id;
        } catch (InvalidPathException ignored) { /* module syntax rather than a path */ }
        int id = byPath.getOrDefault(key,-1);
        if (id>=0) return id;
        String name = key.substring(key.lastIndexOf('/')+1);
        id = byName.getOrDefault(name,-1);
        if (id>=0) return id;
        String[] parts = name.split("::|\\.");
        for (int j=parts.length-1; j>=0; j--) {
            id = byName.getOrDefault(parts[j],-1);
            if (id>=0) return id;
        }
        return -1;
    }
}
