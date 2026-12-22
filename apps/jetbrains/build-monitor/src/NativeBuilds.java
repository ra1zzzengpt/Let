package dev.let.build;

import com.intellij.openapi.project.Project;
import com.jetbrains.cidr.execution.CidrBuildConfiguration;
import com.jetbrains.cidr.execution.CidrBuildTarget;
import com.jetbrains.cidr.execution.build.*;

/** CLion publishes native builds on the project bus instead of BuildViewManager. */
public final class NativeBuilds extends NativeEvents {
    public NativeBuilds(Project project) {
        super(project.getService(Monitor.class).timings);
    }
}

class NativeEvents implements CidrBuildListener {
    private final Timings timings;

    NativeEvents(Timings timings) { this.timings = timings; }

    @Override public void beforeStarted(CidrBuildEvent event) {
        timings.start(event.getBuildId(), title(event), System.currentTimeMillis(), false);
    }

    @Override public void afterFinished(CidrBuildEvent event, CidrBuildResult result) {
        String status = result.getCanceled() ? "Canceled" : result.getSucceeded() ? "Passed" : "Failed";
        timings.finishNative(event.getBuildId(), status, result.getStarted(), result.getDuration(),
                result.getErrors(), result.getWarnings());
    }

    private static String title(CidrBuildEvent event) {
        String task = switch (event.getTaskType()) {
            case BUILD -> "Build";
            case COMPILE -> "Compile";
            case CLEAN -> "Clean";
            case INSTALL -> "Install";
            default -> event.getTaskType().name();
        };
        CidrBuildConfiguration config = event.getBuildConfiguration();
        // CMake exposes getTarget() separately; the shared CIDR API only gives us the profile.
        try {
            if (config.getClass().getMethod("getTarget").invoke(config) instanceof CidrBuildTarget<?> target) {
                return task + " · " + target.getName() + " · " + config.getName();
            }
        } catch (ReflectiveOperationException ignored) {
            // Other build systems may not have a target.
        }
        return task + " · " + config.getName();
    }
}
