package dev.let.replay;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.progress.ProgressIndicator;
import com.intellij.openapi.progress.ProgressManager;
import com.intellij.openapi.progress.Task;
import com.intellij.openapi.project.DumbAwareAction;
import com.intellij.openapi.ui.Messages;
import java.io.IOException;
import java.nio.file.Path;

/** Independent of editor selection and Git. File I/O stays off the event thread. */
public final class ProjectVideoAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent event) {
        var project = event.getProject();
        event.getPresentation().setEnabled(project != null && project.getBasePath() != null);
    }
    @Override public void actionPerformed(AnActionEvent event) {
        var project = event.getProject();
        if (project == null || project.getBasePath() == null) return;
        Path root = Path.of(project.getBasePath());
        ProgressManager.getInstance().run(new Task.Backgroundable(project, "Let Code Replay: scanning project", true) {
            private ProjectSources.Snapshot snapshot;
            private String error;
            @Override public void run(ProgressIndicator indicator) {
                try {
                    snapshot = ProjectSources.collect(root, path -> {
                        indicator.checkCanceled();
                        indicator.setText2(root.relativize(path).toString());
                    });
                } catch (IOException ex) { error = ex.getMessage(); }
            }
            @Override public void onSuccess() {
                if (project.isDisposed()) return;
                if (error != null || snapshot == null || snapshot.scenes().isEmpty()) {
                    Messages.showInfoMessage(project, error != null ? error : "No readable project sources found.", "Let Code Replay");
                    return;
                }
                VideoDialog.openProject(project, snapshot);
            }
        });
    }
}
