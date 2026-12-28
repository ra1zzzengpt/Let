package dev.let.codepet;

import com.intellij.openapi.project.Project;
import com.jetbrains.cidr.execution.build.CidrBuildEvent;
import com.jetbrains.cidr.execution.build.CidrBuildListener;
import com.jetbrains.cidr.execution.build.CidrBuildResult;

/** CLion and RustRover publish native results separately from the Build tool window. */
public final class PetNativeBuilds extends NativeEvents {
    public PetNativeBuilds(Project project) { super(signal -> IdeEvents.post(project, signal)); }
}

class NativeEvents implements CidrBuildListener {
    private final IdeEvents.Listener listener;
    NativeEvents(IdeEvents.Listener listener) { this.listener = listener; }
    @Override public void beforeStarted(CidrBuildEvent event) { listener.react(Signal.BUILDING); }
    @Override public void afterFinished(CidrBuildEvent event, CidrBuildResult result) {
        if (!result.getCanceled()) listener.react(result.getSucceeded() ? Signal.BUILT : Signal.BUILD_FAILED);
    }
}
