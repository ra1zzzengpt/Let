package dev.let.dbmap;

import com.intellij.database.psi.*;
import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.application.ModalityState;
import com.intellij.openapi.application.ReadAction;
import com.intellij.openapi.progress.*;
import java.awt.image.BufferedImage;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.ui.DocumentAdapter;
import com.intellij.util.concurrency.AppExecutorUtil;
import dev.let.shared.ImagePreview;
import java.awt.*;
import java.util.List;
import javax.swing.*;
import javax.swing.event.DocumentEvent;
import static dev.let.dbmap.DatabaseReader.*;

public final class DatabaseMapAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent event) {
        event.getPresentation().setEnabled(event.getProject() != null);
    }
    @Override public void actionPerformed(AnActionEvent event) {
        var project = event.getProject();
        if (project == null) return;
        var element = event.getData(CommonDataKeys.PSI_ELEMENT);
        var source = element instanceof DbDataSource s ? s : element instanceof DbElement e ? e.getDataSource() : null;
        new Viewer(project, source == null ? null : source.getUniqueId()).show();
    }

    private static final class Viewer extends DialogWrapper {
        private final Project project;
        private final JComboBox<Source> sources = new JComboBox<>();
        private final JComboBox<Object> scopes = new JComboBox<>();
        private final JTextField search = new JTextField(15);
        private final JLabel status = new JLabel(), count = new JLabel();
        private final JCheckBox light = new JCheckBox("Light");
        private final JButton back = new JButton("All tables"), refresh = new JButton("Refresh");
        private final MapCanvas view = new MapCanvas(status::setText, this::focus);
        private final Timer debounce = new Timer(160, e -> filter());
        private Schema schema;
        private Schema.Id focus;
        private Diagram diagram;
        private boolean loading, exporting;
        private String notice = "";

        Viewer(Project project, String sourceId) {
            super(project, false, IdeModalityType.MODELESS);
            this.project = project;
            setTitle("Let Database Map"); setOKButtonText("Export PNG…"); setCancelButtonText("Close");
            debounce.setRepeats(false);
            init(); load(sourceId, null);
        }
        @Override protected String getDimensionServiceKey() { return "Let.DatabaseMap"; }
        @Override protected void dispose() { debounce.stop(); super.dispose(); }

        private void load(String source, Schema.Scope scope) {
            if (loading) return;
            loading = true; debounce.stop(); focus = null; schema = null; diagram = null;
            setOKActionEnabled(false); back.setEnabled(false); refresh.setEnabled(false);
            sources.setEnabled(false); scopes.setEnabled(false); search.setEnabled(false);
            view.display(null, "Reading database model…"); count.setText("");
            ReadAction.nonBlocking(() -> {
                try { return DatabaseReader.read(project, source, scope); }
                catch (ProcessCanceledException canceled) { throw canceled; }
                catch (RuntimeException unavailable) { return null; }
            }).expireWith(getDisposable()).expireWhen(project::isDisposed)
              .finishOnUiThread(ModalityState.nonModal(), this::loaded)
              .submit(AppExecutorUtil.getAppExecutorService());
        }

        private void loaded(Result result) {
            if (result != null) {
                sources.removeAllItems(); result.sources().forEach(sources::addItem);
                sources.setSelectedItem(result.current());
                scopes.removeAllItems(); scopes.addItem("All schemas"); result.scopes().forEach(scopes::addItem);
                if (result.scope() != null) scopes.setSelectedItem(result.scope());
                schema = result.model();
                notice = result.loading() ? "Loading in Database — refresh shortly" : "";
            }
            loading = false;
            sources.setEnabled(sources.getItemCount() > 0); scopes.setEnabled(scopes.getItemCount() > 1);
            refresh.setEnabled(true); search.setEnabled(schema != null);
            if (result == null) view.display(null, "Could not read the IDE model. Synchronize in Database, then refresh.");
            else filter();
        }

        private void filter() {
            if (schema == null) return;
            var visible = schema.filter(search.getText(), focus);
            diagram = new Diagram(visible);
            String empty = sources.getItemCount() == 0 ? "Add a data source in the Database tool window, then refresh."
                    : schema.tables().isEmpty() ? "No tables loaded. Select schemas and synchronize in Database, then refresh."
                    : "No matching tables or columns";
            view.display(diagram, empty);
            back.setEnabled(focus != null || !search.getText().isEmpty());
            setOKActionEnabled(!exporting && !diagram.cards.isEmpty());
            String summary = diagram.cards.size() + " tables   ·   " + diagram.wires.size() + " links";
            if (schema.unresolved() > 0) summary += "   ·   " + schema.unresolved() + " unresolved";
            if (schema.truncated()) summary += "   ·   Partial map — select a schema";
            if (!notice.isEmpty()) summary += "   ·   " + notice;
            count.setText(summary);
        }

        private void focus(Schema.Id id) {
            search.setText(""); debounce.stop(); focus = id; filter();
        }
        private String source() { return sources.getSelectedItem() instanceof Source s ? s.id() : null; }
        private Schema.Scope scope() { return scopes.getSelectedItem() instanceof Schema.Scope s ? s : null; }

        @Override protected JComponent createCenterPanel() {
            sources.setPrototypeDisplayValue(new Source("", "Database connection name"));
            scopes.setPrototypeDisplayValue("Catalog and schema");
            // Treat database names as plain text, never Swing HTML.
            for (var combo : List.of(sources, scopes)) {
                var renderer = new DefaultListCellRenderer();
                renderer.putClientProperty("html.disable", true);
                combo.setRenderer(renderer);
            }
            status.putClientProperty("html.disable", true);
            sources.addActionListener(e -> { if (!loading) { search.setText(""); load(source(), null); } });
            scopes.addActionListener(e -> { if (!loading) load(source(), scope()); });
            refresh.addActionListener(e -> load(source(), scope()));
            search.addActionListener(e -> { debounce.stop(); filter(); });
            search.getDocument().addDocumentListener(new DocumentAdapter() {
                @Override protected void textChanged(DocumentEvent e) { focus = null; debounce.restart(); }
            });
            back.addActionListener(e -> focus(null));
            light.addActionListener(e -> view.light(light.isSelected()));
            var fit = new JButton("Fit"); fit.addActionListener(e -> view.fit());
            var reset = new JButton("Arrange"); reset.addActionListener(e -> view.reset());
            var tools = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 2));
            tools.add(sources); tools.add(scopes); tools.add(refresh);
            tools.add(new JLabel("Find")); tools.add(search); tools.add(back);
            tools.add(fit); tools.add(reset); tools.add(light);
            var footer = new JPanel(new BorderLayout(8, 0));
            status.setPreferredSize(new Dimension(320, 24));
            footer.add(status); footer.add(count, BorderLayout.EAST);
            var panel = new JPanel(new BorderLayout(6, 6));
            panel.add(tools, BorderLayout.NORTH); panel.add(view); panel.add(footer, BorderLayout.SOUTH);
            return panel;
        }

        @Override protected void doOKAction() {
            if (exporting || diagram == null || diagram.cards.isEmpty()) return;
            exporting = true; setOKActionEnabled(false);
            var snapshot = new Diagram(diagram);
            var painter = new MapPainter(light.isSelected());
            ProgressManager.getInstance().run(new Task.Backgroundable(project, "Rendering Database Map", false) {
                private BufferedImage image;
                @Override public void run(ProgressIndicator indicator) { image = painter.image(snapshot); }
                @Override public void onSuccess() {
                    if (!isDisposed() && !project.isDisposed()) {
                        new ImagePreview(project, "Let Database Map", "database-map", image).show();
                    }
                }
                @Override public void onFinished() {
                    exporting = false;
                    if (!isDisposed()) setOKActionEnabled(diagram != null && !diagram.cards.isEmpty());
                }
            });
        }
    }
}
