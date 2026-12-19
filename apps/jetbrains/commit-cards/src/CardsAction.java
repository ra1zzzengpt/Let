package dev.let.cards;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import dev.let.shared.Git;
import dev.let.shared.ImagePreview;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.nio.file.Path;
import java.util.List;
import javax.swing.*;

public final class CardsAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent e) { e.getPresentation().setEnabled(e.getProject() != null); }
    @Override public void actionPerformed(AnActionEvent e) {
        var project = e.getProject();
        if (project != null && project.getBasePath() != null) new Picker(project).show();
    }

    private static final class Picker extends DialogWrapper {
        private final Project project;
        private final Path dir;
        private final JComboBox<Git.Commit> commits = new JComboBox<>();
        private final JCheckBox author = new JCheckBox("Include author name");
        private SwingWorker<?, ?> task;
        Picker(Project project) {
            super(project);
            this.project = project;
            dir = Path.of(project.getBasePath());
            setTitle("Let Commit Cards · Loading…");
            setOKButtonText("Preview");
            init();
            setOKActionEnabled(false);
            task = new SwingWorker<List<Git.Commit>, Void>() {
                protected List<Git.Commit> doInBackground() throws Exception { return Git.history(dir, null); }
                protected void done() {
                    if (isCancelled()) return;
                    setTitle("Let Commit Cards");
                    try { get().forEach(commits::addItem); setOKActionEnabled(true); }
                    catch (Exception ex) { setErrorText(ex.getMessage()); }
                }
            };
            task.execute();
        }
        @Override protected JComponent createCenterPanel() {
            var panel = new JPanel(new BorderLayout(8, 8));
            commits.setPreferredSize(new Dimension(620, 38));
            panel.add(commits);
            panel.add(author, BorderLayout.SOUTH);
            return panel;
        }
        @Override protected void doOKAction() {
            Git.Commit commit = (Git.Commit) commits.getSelectedItem();
            if (commit == null) return;
            boolean include = author.isSelected();
            String title = project.getName();
            setErrorText(null);
            setOKActionEnabled(false);
            task = new SwingWorker<BufferedImage, Void>() {
                protected BufferedImage doInBackground() throws Exception {
                    String changes = Git.read(dir, "show", "--format=", "--no-ext-diff", "--no-textconv", "--no-renames",
                            "--numstat", "-z", commit.hash(), "--");
                    return Card.paint(title, commit, Card.stats(changes), include);
                }
                protected void done() {
                    if (isCancelled()) return;
                    setOKActionEnabled(true);
                    try { new ImagePreview(project, "Let Commit Cards", "commit-" + commit.shortId(), get()).show(); }
                    catch (Exception ex) { setErrorText(ex.getMessage()); }
                }
            };
            task.execute();
        }
        @Override protected void dispose() {
            if (task != null) task.cancel(true);
            super.dispose();
        }
    }
}
