package dev.let.codepet;

import com.intellij.openapi.vcs.CheckinProjectPanel;
import com.intellij.openapi.vcs.VcsException;
import com.intellij.openapi.vcs.changes.CommitContext;
import com.intellij.openapi.vcs.checkin.CheckinHandler;
import com.intellij.openapi.vcs.checkin.CheckinHandlerFactory;
import java.util.List;

/** Observe completed IDE commits, not the Commit button or the staging area. */
public final class PetCommits extends CheckinHandlerFactory {
    @Override public CheckinHandler createHandler(CheckinProjectPanel panel, CommitContext context) {
        var project = panel.getProject();
        return handler(signal -> IdeEvents.post(project, signal));
    }
    static CheckinHandler handler(IdeEvents.Listener listener) {
        return new CheckinHandler() {
            @Override public void checkinSuccessful() { listener.react(Signal.COMMITTED); }
            @Override public void checkinFailed(List<VcsException> errors) {
                // CheckinHandlersNotifier also uses this callback for cancellation.
                if (!errors.isEmpty()) listener.react(Signal.COMMIT_FAILED);
            }
        };
    }
}
