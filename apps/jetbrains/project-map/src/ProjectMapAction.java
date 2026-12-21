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
    @Override protected Atlas scan(Path root, Runnable check) throws java.io.IOException {
        return new Atlas(String.valueOf(root.getFileName()),Index.scan(root,check),check);
    }
    @Override protected void show(Project project, Path root, Atlas atlas) {
        new Viewer(project, root, atlas).show();
    }
    private static final class Viewer extends DialogWrapper {
        private final Project project;
        private final Path root;
        private final Atlas atlas;
        private final Network network;
        private final JLabel status = new JLabel(), count = new JLabel();
        private final JTextField search = new JTextField(15);
        private final JComboBox<String> mode = new JComboBox<>(new String[]{"Graph", "Spiral"});
        private final JComboBox<String> depth = new JComboBox<>(new String[]{"Global", "1 hop", "2 hops", "3 hops"});
        private final JCheckBox hide = new JCheckBox("Hide isolated");
        private final JButton open = new JButton("Open");
        private GraphCanvas view;
        private final Timer settle = new Timer(25, e -> advance());
        private int hover = -1, selected = -1, held = -1, steps;
        Viewer(Project project, Path root, Atlas atlas) {
            super(project);
            this.project = project; this.root = root; this.atlas = atlas;
            network = new Network(atlas);
            setTitle("Let Project Map · " + atlas.title);
            setOKButtonText("Export map…"); setCancelButtonText("Close"); init();
        }
        private boolean graph() { return mode.getSelectedIndex()==0; }
        private String query() { return search.getText().strip().toLowerCase(Locale.ROOT); }
        private void advance() {
            if (steps--<=0 || !graph()) { settle.stop(); return; }
            atlas.layout.step(held); view.repaint();
        }
        private void info() {
            int node = hover>=0 ? hover : selected;
            count.setText(atlas.summary());
            open.setEnabled(selected>=0); depth.setEnabled(graph() && selected>=0);
            status.setText(node<0 ? graph() ? "Click to select · Double-click to open · Drag nodes or canvas · Scroll to zoom" :
                    "Click a file to open · Size = lines · Drag to pan · Scroll to zoom" :
                    "File: "+atlas.dots.get(node).path()+"  ·  "+atlas.dots.get(node).lines()+" lines  ·  "+atlas.adjacent.get(node).size()+" links");
        }
        private void filter() {
            settle.stop(); hover = held = -1;
            var visible=atlas.layout.visible;
            visible.set(0,atlas.dots.size());
            String q=query();
            if (graph()) {
                if (selected>=0 && depth.getSelectedIndex()>0) visible.and(atlas.neighbours(selected,depth.getSelectedIndex()));
                for (int i=visible.nextSetBit(0);i>=0;i=visible.nextSetBit(i+1)) {
                    if (hide.isSelected() && atlas.adjacent.get(i).isEmpty() ||
                        !q.isEmpty() && !atlas.dots.get(i).path().toLowerCase(Locale.ROOT).contains(q)) visible.clear(i);
                }
                if (selected>=0 && !visible.get(selected)) {
                    selected=-1;
                    if (depth.getSelectedIndex()!=0) { depth.setSelectedIndex(0); return; }
                }
                if (visible.cardinality()==atlas.dots.size()) network.restore();
                else if (!visible.isEmpty()) {
                    network.arrange(selected>=0 ? selected : visible.nextSetBit(0)); steps=45; settle.restart();
                }
            }
            hide.setEnabled(graph());
            view.reset(); info();
        }
        private void navigate(int i) {
            if (i<0) return;
            var file=VfsUtil.findFile(root.resolve(atlas.dots.get(i).path()),false);
            if (file==null) { status.setText("File unavailable. Reopen the map to rescan."); return; }
            close(CANCEL_EXIT_CODE); new OpenFileDescriptor(project,file).navigate(true);
        }
        @Override protected JComponent createCenterPanel() {
            view = new GraphCanvas(Atlas.WIDTH,Atlas.HEIGHT) {
                @Override protected void draw(Graphics2D g) {
                    int focus = hover>=0 ? hover : selected;
                    if (graph()) network.draw(g,focus,scale()); else atlas.draw(g,hover,query());
                }
                @Override protected int pick(double x, double y) {
                    return graph() ? network.hit(x,y,scale()) : atlas.hit(x,y);
                }
                @Override protected void hover(int i) { if (i!=hover) { hover=i; info(); repaint(); } }
                @Override protected boolean moveNode(int i, double dx, double dy) {
                    if (!graph()) return false;
                    atlas.layout.move(i,dx,dy); held=i; steps=24; settle.start(); return true;
                }
                @Override protected void select(int i, MouseEvent e) {
                    if (!SwingUtilities.isLeftMouseButton(e)) return;
                    if (!graph() || e.getClickCount()>1) { navigate(i); return; }
                    selected=i;
                    if (depth.getSelectedIndex()>0) filter(); else { info(); repaint(); }
                }
            };
            status.setPreferredSize(new Dimension(340,24));
            search.getDocument().addDocumentListener(new DocumentAdapter() {
                @Override protected void textChanged(DocumentEvent e) {
                    if (graph() && depth.getSelectedIndex()>0) depth.setSelectedIndex(0);
                    else filter();
                }
            });
            mode.addActionListener(e -> { selected=-1; depth.setSelectedIndex(0); filter(); });
            hide.addActionListener(e -> filter());
            depth.addActionListener(e -> filter());
            open.addActionListener(e -> navigate(selected));
            var reset = new JButton("Reset");
            reset.addActionListener(e -> {
                selected=-1; search.setText(""); hide.setSelected(false); depth.setSelectedIndex(0); filter();
            });
            var tools = new JPanel(new FlowLayout(FlowLayout.LEFT));
            tools.add(mode); tools.add(new JLabel("Find path")); tools.add(search); tools.add(hide);
            tools.add(depth); tools.add(open); tools.add(reset);
            var footer = new JPanel(new BorderLayout(8,0)); footer.add(status); footer.add(count,BorderLayout.EAST);
            var panel = new JPanel(new BorderLayout(6,6));
            panel.add(tools, BorderLayout.NORTH); panel.add(view); panel.add(footer, BorderLayout.SOUTH);
            info(); return panel;
        }
        @Override protected void dispose() { settle.stop(); super.dispose(); }
        @Override protected void doOKAction() {
            new ImagePreview(project, "Let Project Map", "project-map", graph() ? network.image() : atlas.image()).show();
        }
    }
}
