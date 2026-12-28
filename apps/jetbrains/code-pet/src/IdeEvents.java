package dev.let.codepet;

import com.intellij.build.BuildViewManager;
import com.intellij.build.BuildProgressListener;
import com.intellij.build.events.*;
import com.intellij.execution.ExecutionListener;
import com.intellij.execution.ExecutionManager;
import com.intellij.execution.RunCanceledByUserException;
import com.intellij.execution.executors.DefaultDebugExecutor;
import com.intellij.execution.process.ProcessHandler;
import com.intellij.execution.runners.ExecutionEnvironment;
import com.intellij.openapi.Disposable;
import com.intellij.openapi.progress.ProcessCanceledException;
import com.intellij.openapi.project.Project;
import com.intellij.util.messages.Topic;
import java.util.concurrent.CancellationException;
import javax.swing.SwingUtilities;
import static dev.let.codepet.Signal.*;

/** The project bus keeps optional integrations independent of the installed widgets. */
public final class IdeEvents implements ExecutionListener, BuildProgressListener {
    public interface Listener { void react(Signal signal); }
    private static final Topic<Listener> TOPIC = new Topic<>(Listener.class, Topic.BroadcastDirection.NONE);
    private final Listener listener;

    IdeEvents(Listener listener) { this.listener = listener; }

    static void listen(Project project, Habitat home, Disposable parent) {
        var bus = project.getMessageBus().connect(parent);
        bus.subscribe(TOPIC, home::react);
        var events = new IdeEvents(signal -> post(project, signal));
        bus.subscribe(ExecutionManager.EXECUTION_TOPIC, events);
        project.getService(BuildViewManager.class).addListener(events, parent);
    }

    @Override public void onEvent(Object id, BuildEvent event) {
        if (event instanceof StartBuildEvent) listener.react(BUILDING);
        else if (event instanceof FinishBuildEvent end) {
            var result = end.getResult();
            if (result instanceof SuccessResult) listener.react(BUILT);
            else if (result instanceof FailureResult) listener.react(BUILD_FAILED);
        }
    }

    // Build and process callbacks may run off the EDT. Never block the producer.
    static void post(Project project, Signal signal) {
        SwingUtilities.invokeLater(() -> {
            if (!project.isDisposed()) project.getMessageBus().syncPublisher(TOPIC).react(signal);
        });
    }

    @Override public void processStarted(String id, ExecutionEnvironment env, ProcessHandler handler) {
        listener.react(DefaultDebugExecutor.EXECUTOR_ID.equals(id) ? DEBUG : RUN);
    }
    @Override public void processNotStarted(String id, ExecutionEnvironment env, Throwable cause) {
        if (cause != null && !(cause instanceof RunCanceledByUserException)
                && !(cause instanceof ProcessCanceledException) && !(cause instanceof CancellationException))
            listener.react(EXIT_ERROR);
    }
    @Override public void processTerminated(String id, ExecutionEnvironment env, ProcessHandler handler, int code) {
        if (!Boolean.TRUE.equals(handler.getUserData(ProcessHandler.TERMINATION_REQUESTED)))
            listener.react(code == 0 ? EXIT_OK : EXIT_ERROR);
    }
}
