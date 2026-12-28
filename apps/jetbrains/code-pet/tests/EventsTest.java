package dev.let.codepet;

import com.intellij.build.DefaultBuildDescriptor;
import com.intellij.build.events.impl.*;
import com.intellij.execution.RunCanceledByUserException;
import com.intellij.execution.process.NopProcessHandler;
import com.intellij.execution.process.ProcessHandler;
import com.intellij.openapi.vcs.VcsException;
import com.jetbrains.cidr.execution.build.CidrBuildResult;
import java.util.ArrayList;
import java.util.List;
import static dev.let.codepet.Signal.*;

/** SDK callbacks only: no IDE profile, real process, Git working tree or build is needed. */
public class EventsTest {
    public static void run() {
        var received = new ArrayList<Signal>();
        var events = new IdeEvents(received::add);
        events.onEvent(1, new StartBuildEventImpl(null, "start", null, null,
                new DefaultBuildDescriptor(1, "test", ".", 0), null));
        events.onEvent(1, new FinishEventImpl(2, 1, 1L, "step", null, null, new FailureResultImpl()));
        events.onEvent(1, new FinishBuildEventImpl(1, null, 2L, "done", null, null, new SuccessResultImpl()));
        events.onEvent(2, new FinishBuildEventImpl(2, null, 3L, "skip", null, null, new SkippedResultImpl()));
        events.onEvent(3, new FinishBuildEventImpl(3, null, 4L, "fail", null, null, new FailureResultImpl()));
        assert received.equals(List.of(BUILDING, BUILT, BUILD_FAILED)) : received;
        received.clear();
        var nativeBuilds = new NativeEvents(received::add);
        nativeBuilds.beforeStarted(null);
        nativeBuilds.afterFinished(null, new CidrBuildResult(true, false, 1L));
        nativeBuilds.afterFinished(null, new CidrBuildResult(false, true, 1L));
        nativeBuilds.afterFinished(null, new CidrBuildResult(false, false, 1L));
        assert received.equals(List.of(BUILDING, BUILT, BUILD_FAILED)) : received;
        received.clear();
        var handler = new NopProcessHandler();
        events.processStarted("Debug", null, handler);
        events.processTerminated("Debug", null, handler, 0);
        events.processStarted("Run", null, handler);
        events.processTerminated("Run", null, handler, 1);
        handler.putUserData(ProcessHandler.TERMINATION_REQUESTED, true);
        events.processTerminated("Run", null, handler, 143);
        events.processNotStarted("Run", null, new RunCanceledByUserException());
        events.processNotStarted("Run", null, null);
        events.processNotStarted("Run", null, new IllegalStateException());
        assert received.equals(List.of(DEBUG, EXIT_OK, RUN, EXIT_ERROR, EXIT_ERROR)) : received;
        received.clear();
        var commits = PetCommits.handler(received::add);
        commits.checkinSuccessful();
        commits.checkinFailed(List.of());
        commits.checkinFailed(List.of(new VcsException("test")));
        assert received.equals(List.of(COMMITTED, COMMIT_FAILED)) : received;
    }
}
