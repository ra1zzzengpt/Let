package dev.let.build;

import com.intellij.openapi.project.*;
import com.intellij.openapi.startup.ProjectActivity;
import kotlin.Unit;
import kotlin.coroutines.Continuation;

public final class StartMonitor implements ProjectActivity, DumbAware {
    @Override public Object execute(Project project, Continuation<? super Unit> done) {
        project.getService(Monitor.class);
        return Unit.INSTANCE;
    }
}
