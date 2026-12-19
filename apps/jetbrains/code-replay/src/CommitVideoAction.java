package dev.let.replay;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.ui.components.JBScrollPane;
import com.intellij.ui.table.JBTable;
import dev.let.shared.Git;
import java.awt.*;
import java.awt.event.*;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.function.Consumer;
import javax.swing.*;
import javax.swing.event.*;
import javax.swing.table.DefaultTableCellRenderer;

public final class CommitVideoAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent e) {
        var project = e.getProject();
        e.getPresentation().setEnabled(project != null && project.getBasePath() != null);
    }
    @Override public void actionPerformed(AnActionEvent e) {
        var project = e.getProject();
        if (project == null || project.getBasePath() == null) return;
        var file = e.getData(CommonDataKeys.VIRTUAL_FILE);
        var path = file != null && !file.isDirectory() && file.isInLocalFileSystem() ? file.toNioPath() : null;
        new Picker(project, path).show();
    }

    private static final class Picker extends DialogWrapper {
        private final Project project;
        private final Path file;
        private final CommitList model = new CommitList();
        private final JBTable table = new JBTable(model);
        private final JTextField search = new JTextField();
        private final JComboBox<String> scope = new JComboBox<>();
        private final JLabel summary = new JLabel();
        private final JPanel shortcuts = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 0));
        private SwingWorker<?, ?> task;

        Picker(Project project, Path file) {
            super(project);
            this.project = project;
            this.file = file;
            setTitle("Let Code Replay · Commit Video");
            setOKButtonText("Preview video…");
            init();
            load();
        }
        @Override public JComponent getPreferredFocusedComponent() { return search; }
        private void button(String text, Runnable action) {
            JButton item = new JButton(text);
            item.addActionListener(e -> action.run());
            shortcuts.add(item);
        }
        @Override protected JComponent createCenterPanel() {
            JPanel root = new JPanel(new BorderLayout(8, 12));
            JPanel top = new JPanel(new BorderLayout(8, 8));
            JPanel fields = new JPanel(new BorderLayout(8, 0));
            scope.addItem("Whole project");
            if (file != null) scope.addItem("File: " + file.getFileName());
            scope.addActionListener(e -> load());
            fields.add(scope, BorderLayout.WEST);
            fields.add(search);
            top.add(new JLabel("Search the latest 100 commits by message, author, date or hash"), BorderLayout.NORTH);
            top.add(fields);
            button("+ Latest 3", () -> model.addVisible(3));
            button("+ Latest 5", () -> model.addVisible(5));
            button("+ Latest 10", () -> model.addVisible(10));
            button("Select visible", () -> model.addVisible(model.getRowCount()));
            button("Clear selection", model::clear);
            button("Refresh", this::load);
            top.add(shortcuts, BorderLayout.SOUTH);
            root.add(top, BorderLayout.NORTH);
            search.getDocument().addDocumentListener(new DocumentListener() {
                public void insertUpdate(DocumentEvent e) { filter(); }
                public void removeUpdate(DocumentEvent e) { filter(); }
                public void changedUpdate(DocumentEvent e) { filter(); }
                private void filter() { model.filter(search.getText()); }
            });
            table.setPreferredScrollableViewportSize(new Dimension(870, 380));
            table.setRowHeight(Math.max(30, table.getRowHeight()));
            table.setShowGrid(false);
            table.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
            table.getTableHeader().setReorderingAllowed(false);
            int[] widths = {40, 100, 110, 150, 470};
            for (int i = 0; i < widths.length; i++) table.getColumnModel().getColumn(i).setPreferredWidth(widths[i]);
            table.getColumnModel().getColumn(0).setMaxWidth(45);
            var renderer = new DefaultTableCellRenderer();
            renderer.putClientProperty("html.disable", Boolean.TRUE);
            table.setDefaultRenderer(String.class, renderer);
            table.addMouseListener(new MouseAdapter() {
                @Override public void mouseClicked(MouseEvent e) {
                    int row = table.rowAtPoint(e.getPoint());
                    if (task != null || row < 0 || !SwingUtilities.isLeftMouseButton(e) || table.columnAtPoint(e.getPoint()) <= 0) return;
                    if (e.getClickCount() == 2) preview(List.of(model.at(row)));
                    else model.setValueAt(!Boolean.TRUE.equals(model.getValueAt(row, 0)), row, 0);
                }
            });
            model.addTableModelListener(e -> refresh());
            root.add(new JBScrollPane(table));
            JPanel footer = new JPanel(new BorderLayout(4, 6));
            footer.add(summary, BorderLayout.NORTH);
            footer.add(new JLabel("Click rows to select · Double-click for one commit · Video plays oldest first"));
            root.add(footer, BorderLayout.SOUTH);
            return root;
        }
        private void refresh() {
            boolean ready = task == null;
            for (Component item : shortcuts.getComponents()) item.setEnabled(ready);
            table.setEnabled(ready);
            scope.setEnabled(ready);
            search.setEnabled(ready);
            int n = model.selection().size();
            setOKActionEnabled(ready && n > 0);
            if (ready) summary.setText(model.getRowCount() + " shown   ·   " + n + " selected" +
                    (model.hiddenCount() > 0 ? "   ·   " + model.hiddenCount() + " selected outside filter" : ""));
        }
        private Path dir() { return scope.getSelectedIndex() == 1 ? file.getParent() : Path.of(project.getBasePath()); }
        private String name() { return scope.getSelectedIndex() == 1 ? file.getFileName().toString() : null; }
        private void load() {
            var dir = dir(); var name = name();
            model.load(List.of());
            run("Reading local Git history…", () -> Git.history(dir, name), model::load);
        }
        @Override protected void doOKAction() { preview(model.selection()); }
        private void preview(List<Git.Commit> commits) {
            if (task != null || commits.isEmpty()) return;
            var dir = dir(); var name = name();
            run("Preparing " + commits.size() + " commits…", () -> Changes.scenes(dir, name, commits), scenes -> {
                if (scenes.isEmpty()) setErrorText("No text edits in the selected commits.");
                else VideoDialog.open(project, scenes);
            });
        }
        private <T> void run(String message, Callable<T> work, Consumer<T> success) {
            setErrorText(null);
            task = new SwingWorker<T, Void>() {
                protected T doInBackground() throws Exception { return work.call(); }
                protected void done() {
                    if (isCancelled() || this != task || project.isDisposed()) return;
                    task = null;
                    refresh();
                    try { success.accept(get()); }
                    catch (Exception ex) { setErrorText(ex.getCause() == null ? ex.getMessage() : ex.getCause().getMessage()); }
                }
            };
            refresh();
            summary.setText(message);
            task.execute();
        }
        @Override protected void dispose() {
            if (task != null) task.cancel(true);
            super.dispose();
        }
    }
}
