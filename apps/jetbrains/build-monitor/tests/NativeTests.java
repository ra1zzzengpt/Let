package dev.let.build;

import com.intellij.util.messages.MessageBusOwner;
import com.intellij.util.messages.impl.*;
import com.jetbrains.cidr.execution.CidrBuildConfiguration;
import com.jetbrains.cidr.execution.CidrBuildTarget;
import com.jetbrains.cidr.execution.build.*;
import java.util.List;

public class NativeTests {
    public record Profile(String name) implements CidrBuildConfiguration {
        public String getName() { return "Debug"; }
        public CidrBuildTarget<Profile> getTarget() {
            return new CidrBuildTarget<>() {
                public String getName() { return name; }
                public String getProjectName() { return "demo"; }
                public javax.swing.Icon getIcon() { return null; }
                public boolean isExecutable() { return true; }
                public List<Profile> getBuildConfigurations() { return List.of(Profile.this); }
            };
        }
    }

    public static void run() {
        var timings = new Timings();
        var bus = MessageBusFactoryImpl.createRootBus(new MessageBusOwner() {
            public boolean isDisposed() { return false; }
            public Object createListener(PluginListenerDescriptor desc) { throw new AssertionError(); }
        });
        try {
            bus.simpleConnect().subscribe(CidrBuildListener.TOPIC, new NativeEvents(timings));
            var events = bus.syncPublisher(CidrBuildListener.TOPIC);
            var build = new CidrBuildEvent(new Profile("server"), CidrBuildTaskType.BUILD, CidrBuildId.create());
            var clean = new CidrBuildEvent(() -> "Release", CidrBuildTaskType.CLEAN, CidrBuildId.create());
            events.beforeStarted(build);
            events.beforeStarted(clean);
            var active = timings.snapshot(System.currentTimeMillis());
            assert active.size() == 2 && active.getFirst().title.equals("Build · server · Debug");
            assert active.getLast().title.equals("Clean · Release");
            var failed = new CidrBuildResult(false, false, 100, 450, 2, 3);
            events.afterFinished(build, failed);
            events.afterFinished(build, failed);
            events.afterFinished(clean, new CidrBuildResult(false, true, 200, 300, 0, 0));
            var rows = timings.save().builds;
            assert rows.size() == 2 && rows.getFirst().result.equals("Canceled");
            var row = rows.getLast();
            assert row.started == 100 && row.duration == 450 && row.result.equals("Failed");
            assert row.errors == 2 && row.warnings == 3 && !row.sync;
            events.beforeStarted(build);
            events.afterFinished(build, new CidrBuildResult(true, false, 600, 150, 0, 0));
            assert timings.save().builds.getFirst().result.equals("Passed");
        } finally {
            bus.dispose();
        }
    }
}
