package dev.let.build;

import java.util.*;

/** Merge concurrent event streams by build ID. Only completed summaries go to the workspace. */
public final class Timings {
    public static final class History { public List<Entry> builds = new ArrayList<>(); }
    public static final class Entry {
        public long started, duration, slowest;
        public int errors, warnings;
        public boolean sync;
        public String title = "", result = "Running", stage = "";
    }
    private record Stage(String label, long time) {}
    private static final class Active {
        final Entry entry = new Entry();
        final Map<Object,Stage> stages = new HashMap<>();
    }
    private final Map<Object,Active> current = new LinkedHashMap<>();
    private final History history = new History();
    private long revision;
    public synchronized long revision() { return revision; }
    public synchronized void start(Object id, String label, long time, boolean sync) {
        Active run = new Active(); run.entry.sync = sync; run.entry.started = time; run.entry.title = clip(label);
        current.put(id, run); revision++;
    }
    private static String clip(String value) { return value.substring(0, Math.min(140, value.length())); }
    public synchronized void stage(Object id, Object key, String name, long time) {
        var run = current.get(id);
        if (run != null && run.stages.size() < 10000) run.stages.put(key, new Stage(clip(name), time));
    }
    public synchronized void endStage(Object id, Object key, long time) {
        var run = current.get(id);
        if (run == null) return;
        var stage = run.stages.remove(key);
        if (stage != null && time - stage.time > run.entry.slowest) {
            run.entry.slowest = time - stage.time; run.entry.stage = stage.label; revision++;
        }
    }
    public synchronized void issue(Object id, boolean error) {
        var run = current.get(id);
        if (run == null) return;
        if (error) run.entry.errors++; else run.entry.warnings++;
        revision++;
    }
    public synchronized void finish(Object id, String result, long time) {
        var run = current.remove(id);
        if (run == null) return;
        complete(run.entry, result, time - run.entry.started);
    }
    // Native builds report authoritative timings and issue totals at completion.
    public synchronized void finishNative(Object id, String result, long started, long duration, int errors, int warnings) {
        var run = current.remove(id);
        if (run == null) return;
        run.entry.started = started;
        run.entry.errors = errors;
        run.entry.warnings = warnings;
        complete(run.entry, result, duration);
    }
    private void complete(Entry entry, String result, long duration) {
        entry.duration = Math.max(0, duration);
        entry.result = result;
        history.builds.addFirst(entry);
        if (history.builds.size() > 100) history.builds.removeLast();
        revision++;
    }
    public synchronized History save() {
        var state = new History(); state.builds.addAll(history.builds); return state;
    }
    public synchronized void restore(History state) {
        history.builds.clear(); history.builds.addAll(state.builds.stream().limit(100).toList()); revision++;
    }
    public synchronized List<Entry> snapshot(long now) {
        var rows = new ArrayList<Entry>();
        for (var run : current.values()) {
            Entry src = run.entry, copy = new Entry();
            copy.sync = src.sync; copy.title = src.title; copy.started = src.started; copy.duration = Math.max(0, now-src.started);
            copy.stage = src.stage; copy.slowest = src.slowest;
            copy.errors = src.errors; copy.warnings = src.warnings; rows.add(copy);
        }
        rows.addAll(history.builds); return rows;
    }
}
