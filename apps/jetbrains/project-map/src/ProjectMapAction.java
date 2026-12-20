package dev.let.map;

import com.intellij.openapi.fileEditor.OpenFileDescriptor;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.openapi.vfs.VfsUtil;
import com.intellij.ui.DocumentAdapter;
import dev.let.shared.*;
import java.awt.*;
import java.awt.event.*;
import java.nio.file.Path;
import java.util.Locale;
import javax.swing.*;
import javax.swing.event.DocumentEvent;

public final class ProjectMapAction extends SourceAction<Atlas> {
    public ProjectMapAction() { super("Let Project Map"); }
    @Override protected Atlas prepare(Path root, Sources.Snapshot snapshot, Runnable check) {
        return new Atlas(root.getFileName().toString(), snapshot.files(), check);
    }
    @Override protected void show(Project project, Path root, Atlas atlas) {
        new Viewer(project, root, atlas).show();
    }
    private static final class Viewer extends DialogWrapper {
        private final Project project;
        private final Path root;
        private final Atlas atlas;
        private final JLabel status = new JLabel();
        private final JTextField search = new JTextField(20);
        private static final String HELP = "Scroll to zoom · Drag to pan · Click a file to open · Size = lines · Links = inferred imports";
        private double zoom = 1, x, y;
        private int hover = -1;
        Viewer(Project project, Path root, Atlas atlas) {
            super(project);
            this.project = project; this.root = root; this.atlas = atlas;
            setTitle("Let Project Map · " + atlas.title);
            setOKButtonText("Export map…"); setCancelButtonText("Close"); init();
        }
        @Override protected JComponent createCenterPanel() {
            var view = new JPanel() {
                double scale() { return zoom * Math.min(getWidth() / (double)Atlas.WIDTH, getHeight() / (double)Atlas.HEIGHT); }
                int hit(MouseEvent e) { return atlas.hit((e.getX()-x)/scale(), (e.getY()-y)/scale()); }
                @Override protected void paintComponent(Graphics graphics) {
                    super.paintComponent(graphics);
                    Graphics2D g = (Graphics2D)graphics.create();
                    try {
                        g.translate(x, y); g.scale(scale(), scale());
                        atlas.draw(g, hover, search.getText().strip().toLowerCase(Locale.ROOT));
                    } finally { g.dispose(); }
                }
            };
            view.setPreferredSize(new Dimension(900, 570));
            view.setBackground(new Color(0x111219));
            status.setText(HELP);
            status.setPreferredSize(new Dimension(300, 24));
            var mouse = new MouseAdapter() {
                private Point last;
                @Override public void mousePressed(MouseEvent e) { last = e.getPoint(); }
                @Override public void mouseDragged(MouseEvent e) {
                    if (last == null) return;
                    x += e.getX()-last.x; y += e.getY()-last.y; last = e.getPoint(); view.repaint();
                }
                @Override public void mouseWheelMoved(MouseWheelEvent e) {
                    double old = zoom;
                    zoom = Math.clamp(zoom * Math.pow(1.15, -e.getPreciseWheelRotation()), .5, 10);
                    x = e.getX() - (e.getX()-x)*zoom/old; y = e.getY() - (e.getY()-y)*zoom/old;
                    view.repaint();
                }
                @Override public void mouseMoved(MouseEvent e) {
                    int i = view.hit(e);
                    if (i == hover) return;
                    hover = i;
                    status.setText(i < 0 ? HELP : "File: " + atlas.dots.get(i).path() + "  ·  " + atlas.dots.get(i).lines() + " lines");
                    view.repaint();
                }
                @Override public void mouseClicked(MouseEvent e) {
                    int i = view.hit(e);
                    if (i < 0 || !SwingUtilities.isLeftMouseButton(e)) return;
                    var file = VfsUtil.findFile(root.resolve(atlas.dots.get(i).path()), false);
                    if (file == null) { status.setText("File unavailable. Reopen the map to rescan."); return; }
                    close(CANCEL_EXIT_CODE);
                    new OpenFileDescriptor(project, file).navigate(true);
                }
            };
            view.addMouseListener(mouse); view.addMouseMotionListener(mouse); view.addMouseWheelListener(mouse);
            search.getDocument().addDocumentListener(new DocumentAdapter() {
                @Override protected void textChanged(DocumentEvent e) { view.repaint(); }
            });
            var reset = new JButton("Reset");
            reset.addActionListener(e -> { zoom = 1; x = y = 0; hover = -1; search.setText(""); status.setText(HELP); view.repaint(); });
            var tools = new JPanel(new FlowLayout(FlowLayout.LEFT));
            tools.add(new JLabel("Find path")); tools.add(search); tools.add(reset);
            var panel = new JPanel(new BorderLayout(6, 6));
            panel.add(tools, BorderLayout.NORTH); panel.add(view); panel.add(status, BorderLayout.SOUTH);
            return panel;
        }
        @Override protected void doOKAction() {
            new ImagePreview(project, "Let Project Map", "project-map", atlas.image()).show();
        }
    }
}
