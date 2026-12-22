package dev.let.build;

import com.intellij.openapi.project.*;
import com.intellij.openapi.wm.*;
import com.intellij.ui.components.JBScrollPane;
import com.intellij.ui.table.JBTable;
import java.awt.*;
import java.awt.event.HierarchyEvent;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.List;
import javax.swing.*;
import javax.swing.table.AbstractTableModel;

public final class Dashboard implements ToolWindowFactory, DumbAware {
    private static String elapsed(long ms) {
        return ms < 1000 ? ms + " ms" : ms < 60000 ? String.format("%.2f s", ms/1000.) :
                String.format("%d:%02d min", ms/60000, ms/1000%60);
    }
    private static class Rows extends AbstractTableModel {
        private static final DateTimeFormatter CLOCK = DateTimeFormatter.ofPattern("dd MMM HH:mm:ss").withZone(ZoneId.systemDefault());
        private static final String[] HEAD = {"Started", "Build", "Result", "Duration", "Errors", "Warnings", "Longest stage"};
        List<Timings.Entry> entries = List.of();
        @Override public int getRowCount() { return entries.size(); }
        @Override public int getColumnCount() { return HEAD.length; }
        @Override public String getColumnName(int c) { return HEAD[c]; }
        @Override public Object getValueAt(int r, int c) {
            var b = entries.get(r);
            return switch (c) {
                case 0 -> CLOCK.format(Instant.ofEpochMilli(b.started));
                case 1 -> b.sync ? "Sync · " + b.title : b.title;
                case 2 -> b.result;
                case 3 -> elapsed(b.duration);
                case 4 -> b.errors;
                case 5 -> b.warnings;
                default -> b.stage.isEmpty() ? "—" : elapsed(b.slowest) + " · " + b.stage;
            };
        }
    }
    private static class Trend extends JComponent {
        List<Timings.Entry> data = List.of();
        @Override protected void paintComponent(Graphics g) {
            int n = Math.min(40, data.size());
            double max = Math.max(1, data.stream().limit(n).mapToLong(b -> b.duration).max().orElse(0));
            int dx = Math.max(3, getWidth()/40);
            for (int i = 0; i < n; i++) {
                var b = data.get(i);
                int height = Math.max(2, (int)(b.duration/max*getHeight()));
                g.setColor(new Color(switch (b.result) {
                    case "Failed" -> 0xe98181;
                    case "Passed" -> 0x59b49b;
                    default -> 0x799ee6;
                }));
                g.fillRect(getWidth()-(i+1)*dx, getHeight()-height, dx-2, height);
            }
        }
    }
    @Override public void createToolWindowContent(Project project, ToolWindow window) {
        var times = project.getService(Monitor.class).timings;
        var model = new Rows();
        var table = new JBTable(model);
        table.getEmptyText().setText("Build or sync the project in the IDE to see timings");
        table.getColumnModel().getColumn(1).setPreferredWidth(210);
        table.getColumnModel().getColumn(6).setPreferredWidth(260);
        var label = new JLabel();
        var graph = new Trend(); graph.setPreferredSize(new Dimension(280, 36));
        var clear = new JButton("Clear history"); clear.addActionListener(e -> times.restore(new Timings.History()));
        var header = new JPanel(new BorderLayout(12,0));
        header.add(label, BorderLayout.WEST); header.add(graph); header.add(clear, BorderLayout.EAST);
        var panel = new JPanel(new BorderLayout(4,6));
        panel.setBorder(BorderFactory.createEmptyBorder(6,8,4,8));
        panel.add(header, BorderLayout.NORTH); panel.add(new JBScrollPane(table));
        var refresh = new Runnable() {
            private long last = -1;
            @Override public void run() {
                long rev = times.revision();
                if (rev == last && model.entries.stream().noneMatch(b -> b.result.equals("Running"))) return;
                last = rev;
                model.entries = times.snapshot(System.currentTimeMillis()); model.fireTableDataChanged();
                var done = model.entries.stream().filter(b -> !b.result.equals("Running")).toList();
                graph.data = model.entries.stream().filter(b -> !b.sync).toList(); graph.repaint();
                var stats = done.stream().filter(b -> !b.sync).mapToLong(b -> b.duration).summaryStatistics();
                long syncs = done.size() - stats.getCount();
                clear.setEnabled(!done.isEmpty());
                String summary = stats.getCount() == 0 ? "No completed builds" : stats.getCount() + " builds   ·   avg "
                        + elapsed((long)stats.getAverage()) + "   ·   max " + elapsed(stats.getMax());
                label.setText(syncs == 0 ? summary : summary + "   ·   " + syncs + (syncs == 1 ? " sync" : " syncs"));
            }
        };
        var timer = new Timer(500, e -> refresh.run());
        panel.addHierarchyListener(e -> {
            if ((e.getChangeFlags() & HierarchyEvent.SHOWING_CHANGED) == 0) return;
            if (panel.isShowing()) { refresh.run(); timer.start(); } else timer.stop();
        });
        var manager = window.getContentManager();
        var content = manager.getFactory().createContent(panel, "", false);
        content.setDisposer(timer::stop); manager.addContent(content);
    }
}
