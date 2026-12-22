package dev.let.build;

import com.intellij.build.DefaultBuildDescriptor;
import com.intellij.build.events.MessageEvent;
import com.intellij.build.events.impl.*;

public class EventTests {
    public static void run() {
        var timings = new Timings();
        var builds = Monitor.listener(timings, false);
        var syncs = Monitor.listener(timings, true);
        // Both views can report the same ID while a Cargo reload overlaps a build.
        var id = 1;
        var events = new BuildEventsImpl();
        var success = new SuccessResultImpl();
        builds.onEvent(id, events.startBuild("Building", new DefaultBuildDescriptor(id, "Build", ".", 10)).build());
        syncs.onEvent(id, events.startBuild("Loading", new DefaultBuildDescriptor(id, "Cargo", ".", 20)).build());
        syncs.onEvent(id, events.start(2, "cargo check").withParentId(id).withTime(30L).build());
        syncs.onEvent(id, events.message("unused", MessageEvent.Kind.WARNING).withParentId(2).build());
        syncs.onEvent(id, events.finish(2, "done", success).withParentId(id).withTime(55L).build());
        assert timings.snapshot(60).getLast().sync;
        syncs.onEvent(id, events.finishBuild(id, "done", success).withTime(70L).build());
        builds.onEvent(id, events.message("error", MessageEvent.Kind.ERROR).withParentId(id).build());
        builds.onEvent(id, events.finishBuild(id, "failed", new FailureResultImpl()).withTime(90L).build());
        var restored = new Timings();
        restored.restore(timings.save());
        var rows = restored.snapshot(100);
        assert rows.size() == 2;
        var build = rows.getFirst();
        assert !build.sync && build.duration == 80 && build.result.equals("Failed");
        assert build.errors == 1 && build.warnings == 0 && build.stage.isEmpty();
        var sync = rows.getLast();
        assert sync.sync && sync.duration == 50 && sync.result.equals("Passed");
        assert sync.errors == 0 && sync.warnings == 1;
        assert sync.slowest == 25 && sync.stage.equals("cargo check");
    }
}
