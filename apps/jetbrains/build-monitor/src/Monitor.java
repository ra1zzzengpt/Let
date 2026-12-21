package dev.let.build;

import com.intellij.build.*;
import com.intellij.build.events.*;
import com.intellij.openapi.Disposable;
import com.intellij.openapi.components.*;
import com.intellij.openapi.project.Project;

@State(name="LetBuildMonitor", storages=@Storage(StoragePathMacros.WORKSPACE_FILE))
public final class Monitor implements Disposable, BuildProgressListener, PersistentStateComponent<Timings.History> {
    final Timings timings = new Timings();
    public Monitor(Project project) {
        project.getService(BuildViewManager.class).addListener(this, this);
    }
    @Override public void dispose() {} // the parent disposable detaches the listener
    @Override public Timings.History getState() { return timings.save(); }
    @Override public void loadState(Timings.History state) { timings.restore(state); }
    @Override public void onEvent(Object id, BuildEvent event) {
        long time = event.getEventTime();
        if (event instanceof StartBuildEvent start) timings.start(id, start.getBuildDescriptor().getTitle(), time);
        else if (event instanceof FinishBuildEvent end) {
            var result = end.getResult();
            timings.finish(id, result instanceof FailureResult ? "Failed" : result instanceof SkippedResult ? "Skipped" :
                    result instanceof SuccessResult ? "Passed" : "Finished", time);
        } else if (event instanceof StartEvent) timings.stage(id, event.getId(), event.getMessage(), time);
        else if (event instanceof FinishEvent) timings.endStage(id, event.getId(), time);
        else if (event instanceof MessageEvent message) {
            switch (message.getKind()) {
                case ERROR -> timings.issue(id, true);
                case WARNING -> timings.issue(id, false);
                default -> { }
            }
        }
    }
}
