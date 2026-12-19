package dev.let.tree;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.ide.CopyPasteManager;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.ui.components.JBScrollPane;
import java.awt.*;
import java.awt.datatransfer.StringSelection;
import java.nio.file.Path;
import javax.swing.*;

public final class TreeAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent event) { event.getPresentation().setEnabled(event.getProject() != null); }
    @Override public void actionPerformed(AnActionEvent event) {
        Project project = event.getProject();
        if (project == null || project.getBasePath() == null) return;
        var selected = event.getData(CommonDataKeys.VIRTUAL_FILE);
        Path root = selected != null && selected.isDirectory() && selected.isInLocalFileSystem()
                ? selected.toNioPath() : Path.of(project.getBasePath());
        new Preview(project, root).show();
    }

    private static final class Preview extends DialogWrapper {
        private final Path root;
        private final JSpinner depth = new JSpinner(new SpinnerNumberModel(4, 1, 16, 1));
        private final JCheckBox dirs = new JCheckBox("Folders only"), md = new JCheckBox("Markdown", true);
        private final JTextArea text = new JTextArea(24, 70);
        private SwingWorker<String, Void> worker;

        Preview(Project project, Path root) {
            super(project);
            this.root = root;
            setTitle("Let Project Tree · " + root.getFileName());
            setOKButtonText("Copy");
            init();
            refresh();
        }
        @Override protected JComponent createCenterPanel() {
            var panel = new JPanel(new BorderLayout(8, 8));
            var options = new JPanel(new FlowLayout(FlowLayout.LEFT));
            options.add(new JLabel("Depth")); options.add(depth); options.add(dirs); options.add(md);
            depth.addChangeListener(e -> refresh());
            dirs.addActionListener(e -> refresh());
            text.setFont(new Font(Font.MONOSPACED, Font.PLAIN, 14));
            text.setEditable(false);
            panel.add(options, BorderLayout.NORTH);
            panel.add(new JBScrollPane(text));
            return panel;
        }
        private void refresh() {
            if (worker != null) worker.cancel(true);
            setOKActionEnabled(false);
            text.setText("Reading folders…");
            int levels = (int) depth.getValue();
            boolean only = dirs.isSelected();
            worker = new SwingWorker<>() {
                protected String doInBackground() throws Exception { return new Tree(only, this::isCancelled).render(root, levels); }
                protected void done() {
                    if (isCancelled() || this != worker) return;
                    try { text.setText(get()); text.setCaretPosition(0); setOKActionEnabled(true); }
                    catch (Exception ex) { text.setText("Cannot read directory: " + ex.getMessage()); }
                }
            };
            worker.execute();
        }
        @Override protected void doOKAction() {
            String result = md.isSelected() ? "```text\n" + text.getText() + "```\n" : text.getText();
            CopyPasteManager.getInstance().setContents(new StringSelection(result));
            super.doOKAction();
        }
        @Override protected void dispose() {
            if (worker != null) worker.cancel(true);
            super.dispose();
        }
    }
}
