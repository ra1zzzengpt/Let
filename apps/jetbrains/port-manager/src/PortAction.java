package dev.let.ports;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.ui.DocumentAdapter;
import com.intellij.ui.table.JBTable;
import com.intellij.ui.components.JBScrollPane;
import java.awt.*;
import java.awt.datatransfer.StringSelection;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import javax.swing.*;
import javax.swing.event.DocumentEvent;
import javax.swing.table.DefaultTableModel;

public final class PortAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent event) {
        event.getPresentation().setEnabled(event.getProject() != null);
    }
    @Override public void actionPerformed(AnActionEvent event) {
        if (event.getProject() != null) new Viewer(event.getProject()).show();
    }
    private static final class Viewer extends DialogWrapper {
        private final Path root;
        private final JTextField search = new JTextField(22);
        private final JCheckBox local = new JCheckBox("Project only");
        private final JButton refresh = new JButton("Refresh");
        private final JLabel status = new JLabel();
        private List<Listeners.Row> rows = List.of();
        private final DefaultTableModel model = new DefaultTableModel(
                new String[]{"Port", "Protocol", "Address", "Process", "PID", "Working directory"}, 0) {
            @Override public Class<?> getColumnClass(int i) { return i == 0 ? Integer.class : String.class; }
            @Override public boolean isCellEditable(int r, int c) { return false; }
        };
        Viewer(Project project) {
            super(project);
            root = project.getBasePath() == null ? null : Path.of(project.getBasePath());
            setTitle("Let Port Manager"); setOKButtonText("Close"); init(); load();
        }
        @Override protected Action[] createActions() { return new Action[]{getOKAction()}; }
        private void filter() {
            String q = search.getText().strip().toLowerCase(Locale.ROOT);
            model.setRowCount(0);
            for (var r : rows) {
                if (local.isSelected() && !r.inProject(root)) continue;
                Object[] values = {r.port(), r.protocol(), r.address(), r.process(), r.pid(), r.directory()};
                if (q.isEmpty() || java.util.Arrays.toString(values).toLowerCase(Locale.ROOT).contains(q)) model.addRow(values);
            }
            status.setText(model.getRowCount() + " / " + rows.size() + " listeners · Process details depend on OS permissions");
        }
        private void load() {
            refresh.setEnabled(false); status.setText("Reading local sockets…");
            var app = ApplicationManager.getApplication();
            app.executeOnPooledThread(() -> {
                try {
                    var data = Listeners.read();
                    SwingUtilities.invokeLater(() -> {
                        if (isDisposed()) return;
                        rows = data; filter(); refresh.setEnabled(true);
                    });
                } catch (Exception ex) {
                    SwingUtilities.invokeLater(() -> {
                        if (isDisposed()) return;
                        rows = List.of(); filter(); refresh.setEnabled(true);
                        status.setText("Cannot read listeners. Requires Linux and iproute2 (ss) in PATH.");
                    });
                }
            });
        }
        @Override protected JComponent createCenterPanel() {
            var table = new JBTable(model);
            table.setAutoCreateRowSorter(true);
            table.getColumnModel().getColumn(5).setPreferredWidth(285);
            table.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
            var copy = new JButton("Copy port"); copy.setEnabled(false);
            table.getSelectionModel().addListSelectionListener(e -> copy.setEnabled(table.getSelectedRow() >= 0));
            copy.addActionListener(e -> {
                if (table.getSelectedRow() >= 0) Toolkit.getDefaultToolkit().getSystemClipboard().setContents(
                        new StringSelection(table.getValueAt(table.getSelectedRow(), 0).toString()), null);
            });
            search.getDocument().addDocumentListener(new DocumentAdapter() {
                @Override protected void textChanged(DocumentEvent e) { filter(); }
            });
            local.setEnabled(root != null); local.addActionListener(e -> filter());
            refresh.addActionListener(e -> load());
            var bar = new JPanel(new FlowLayout(FlowLayout.LEFT));
            bar.add(new JLabel("Filter")); bar.add(search); bar.add(local); bar.add(copy); bar.add(refresh);
            var panel = new JPanel(new BorderLayout(6,6)); panel.setPreferredSize(new Dimension(810,425));
            panel.add(bar, BorderLayout.NORTH); panel.add(new JBScrollPane(table)); panel.add(status, BorderLayout.SOUTH);
            return panel;
        }
    }
}
