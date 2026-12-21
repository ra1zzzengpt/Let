package dev.let.galaxy;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.progress.*;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.*;
import com.intellij.ui.DocumentAdapter;
import dev.let.shared.GraphCanvas;
import java.awt.*;
import java.awt.datatransfer.StringSelection;
import java.awt.event.MouseEvent;
import java.awt.geom.*;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import javax.swing.*;
import javax.swing.event.DocumentEvent;

public final class GalaxyAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent e) { e.getPresentation().setEnabled(e.getProject()!=null); }
    @Override public void actionPerformed(AnActionEvent e) {
        Project project = e.getProject();
        if (project == null || project.getBasePath() == null) return;
        var selected = e.getData(CommonDataKeys.VIRTUAL_FILE);
        Path root = selected != null && selected.isDirectory() && selected.isInLocalFileSystem() ?
                selected.toNioPath() : Path.of(project.getBasePath());
        ProgressManager.getInstance().run(new Task.Backgroundable(project,"Let Git Galaxy",true) {
            private Galaxy galaxy;
            private String error;
            @Override public void run(ProgressIndicator indicator) {
                try { galaxy = Galaxy.load(root); indicator.checkCanceled(); }
                catch (IOException ex) { error = ex.getMessage(); }
                catch (InterruptedException ex) { Thread.currentThread().interrupt(); error = "Interrupted"; }
            }
            @Override public void onSuccess() {
                if (project.isDisposed()) return;
                if (galaxy != null) new Viewer(project,galaxy).show();
                else Messages.showInfoMessage(project,error,"Let Git Galaxy");
            }
        });
    }
    private static final class Viewer extends DialogWrapper {
        private final Galaxy galaxy;
        private final JTextField search = new JTextField(22);
        private final JLabel count = new JLabel();
        private final JTextArea detail = new JTextArea(3,62);
        private final BitSet matches = new BitSet();
        private int selected, hover = -1;
        Viewer(Project project, Galaxy galaxy) {
            super(project); this.galaxy = galaxy;
            setTitle("Let Git Galaxy"); setCancelButtonText("Close"); init();
        }
        @Override protected Action[] createActions() { return new Action[]{getCancelAction()}; }
        private void describe() {
            var star = galaxy.stars.get(hover < 0 ? selected : hover);
            detail.setText(star.shortId()+"   ·   "+star.author()+"   ·   "+star.date()+"   "+star.refs()+"\n"+
                    star.title()+"\nParents: "+String.join("  ",star.parents().stream().map(s->s.substring(0,8)).toList()));
            detail.setCaretPosition(0);
        }
        @Override protected JComponent createCenterPanel() {
            var view = new GraphCanvas(1000,630) {
                @Override protected int pick(double x, double y) {
                    double best = Math.max(8, 10/scale()); int index = -1;
                    for (int i=0; i<galaxy.stars.size(); i++) {
                        var s = galaxy.stars.get(i);
                        double distance = Point2D.distance(s.x(),s.y(),x,y);
                        if (distance < best) { best = distance; index = i; }
                    }
                    return index;
                }
                @Override protected void select(int i, MouseEvent e) { selected = i; describe(); repaint(); }
                @Override protected void hover(int i) { if (hover != i) { hover = i; describe(); repaint(); } }
                @Override protected void draw(Graphics2D g) {
                    int focus = hover < 0 ? selected : hover;
                    g.setColor(new Color(0x242636));
                    for (int r=1;r<=5;r++) g.drawOval(500-90*r,315-59*r,180*r,118*r);
                    for (var edge : galaxy.edges) {
                        var a = galaxy.stars.get(edge.child()); var b = galaxy.stars.get(edge.parent());
                        boolean lit = edge.child()==focus || edge.parent()==focus;
                        g.setColor(lit ? Color.WHITE : new Color(edge.merge()?0xbb8bcd:0x454963));
                        g.setStroke(new BasicStroke(lit ? 2f : 1f));
                        g.draw(new Line2D.Double(a.x(),a.y(),b.x(),b.y()));
                    }
                    g.setFont(new Font("SansSerif",Font.BOLD,13));
                    for (int i=0; i<galaxy.stars.size(); i++) {
                        var star = galaxy.stars.get(i);
                        double r = star.merge()?6:star.refs().isEmpty()?3.7:7;
                        Color ink = !star.refs().isEmpty() ? new Color(0xffcf85) :
                                star.merge()?new Color(0xd5a3ff):new Color(0x8bcbd9);
                        if (!matches.get(i) && i!=focus) ink = new Color(0x444350);
                        g.setColor(new Color(ink.getRGB() & 0x00ffffff | 0x39000000,true));
                        g.fill(new Ellipse2D.Double(star.x()-2*r,star.y()-2*r,4*r,4*r));
                        g.setColor(ink); g.fill(new Ellipse2D.Double(star.x()-r,star.y()-r,2*r,2*r));
                        if (focus==i || selected==i) {
                            g.setColor(Color.WHITE); g.draw(new Ellipse2D.Double(star.x()-11,star.y()-11,22,22));
                        }
                        if (i==focus || !star.refs().isEmpty() && (i<12 || scale()>1.8)) {
                            String text = star.refs().isEmpty()?star.shortId():star.refs();
                            g.drawString(text.substring(0,Math.min(32,text.length())),(float)star.x()+12,(float)star.y()-7);
                        }
                    }
                }
            };
            Runnable filter = () -> {
                String q = search.getText().strip().toLowerCase(Locale.ROOT);
                matches.clear();
                for (int i=0; i<galaxy.stars.size(); i++) if (galaxy.stars.get(i).matches(q)) matches.set(i);
                if (!matches.isEmpty()) selected = matches.nextSetBit(0);
                count.setText(matches.cardinality()+" / "+galaxy.stars.size()); describe(); view.repaint();
            };
            search.getDocument().addDocumentListener(new DocumentAdapter() {
                @Override protected void textChanged(DocumentEvent e) { filter.run(); }
            });
            search.addActionListener(e -> {
                if (matches.isEmpty()) return;
                int next = matches.nextSetBit(selected+1);
                selected = next<0 ? matches.nextSetBit(0) : next; describe(); view.repaint();
            });
            var copy = new JButton("Copy SHA");
            copy.addActionListener(e -> Toolkit.getDefaultToolkit().getSystemClipboard().setContents(
                    new StringSelection(galaxy.stars.get(selected).id()),null));
            var reset = new JButton("Reset");
            reset.addActionListener(e -> { search.setText(""); selected = 0; view.reset(); describe(); });
            var bar = new JPanel(new FlowLayout(FlowLayout.LEFT));
            bar.add(new JLabel("Find · Enter for next")); bar.add(search); bar.add(count); bar.add(copy); bar.add(reset);
            detail.setEditable(false); detail.setLineWrap(true); detail.setOpaque(false); filter.run();
            var panel = new JPanel(new BorderLayout(6,6));
            panel.add(bar, BorderLayout.NORTH); panel.add(view); panel.add(new JScrollPane(detail), BorderLayout.SOUTH);
            return panel;
        }
    }
}
