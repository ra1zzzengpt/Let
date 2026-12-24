package dev.let.minimap;

import com.intellij.openapi.Disposable;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.editor.Document;
import com.intellij.openapi.editor.FoldRegion;
import com.intellij.openapi.editor.LogicalPosition;
import com.intellij.openapi.editor.VisualPosition;
import com.intellij.openapi.editor.colors.EditorColorsListener;
import com.intellij.openapi.editor.colors.EditorColorsManager;
import com.intellij.openapi.editor.colors.EditorColorsScheme;
import com.intellij.openapi.editor.event.CaretEvent;
import com.intellij.openapi.editor.event.CaretListener;
import com.intellij.openapi.editor.event.DocumentEvent;
import com.intellij.openapi.editor.event.DocumentListener;
import com.intellij.openapi.editor.event.SelectionEvent;
import com.intellij.openapi.editor.event.SelectionListener;
import com.intellij.openapi.editor.event.VisibleAreaEvent;
import com.intellij.openapi.editor.event.VisibleAreaListener;
import com.intellij.openapi.editor.ex.EditorEx;
import com.intellij.openapi.editor.ex.FoldingListener;
import com.intellij.openapi.editor.ex.RangeHighlighterEx;
import com.intellij.openapi.editor.highlighter.HighlighterIterator;
import com.intellij.openapi.editor.impl.event.MarkupModelListener;
import com.intellij.openapi.editor.markup.RangeHighlighter;
import com.intellij.openapi.editor.markup.TextAttributes;
import com.intellij.openapi.util.Disposer;
import java.awt.Color;
import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.MouseWheelEvent;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.List;
import javax.swing.JCheckBoxMenuItem;
import javax.swing.JComponent;
import javax.swing.JMenu;
import javax.swing.JMenuItem;
import javax.swing.JPopupMenu;
import javax.swing.JRadioButtonMenuItem;
import javax.swing.SwingUtilities;
import javax.swing.Timer;

/**
 * Interactive VS Code-style code minimap panel attached beside an IntelliJ editor.
 */
public final class MinimapPanel extends JComponent implements Disposable {
    private static final int REBUILD_DEBOUNCE_MS = 70;
    private static final Font BADGE_FONT = new Font(Font.MONOSPACED, Font.BOLD, 10);

    private final EditorEx editor;
    private final Timer rebuildTimer;
    private final Runnable settingsListener;

    private BufferedImage cachedImage;
    private boolean dirty = true;
    private int cacheWidth;
    private int cacheHeight;
    private int cacheFirstLine = -1;
    private int cacheLastLine = -1;
    private int cacheMapScrollY = -1;
    private int cacheLineStep = -1;
    private boolean cacheSyntaxColors = true;
    private long cacheStamp = -1;

    private boolean hovered;
    private int hoverY = -1;
    private boolean dragging;
    private boolean draggingSlider;
    private int sliderGrabOffset;
    private boolean disposed;

    public MinimapPanel(EditorEx editor) {
        this.editor = editor;
        setOpaque(true);
        setFocusable(false);
        setCursor(Cursor.getPredefinedCursor(Cursor.DEFAULT_CURSOR));
        updatePreferredSize();

        this.rebuildTimer = new Timer(REBUILD_DEBOUNCE_MS, e -> {
            dirty = true;
            repaint();
        });
        this.rebuildTimer.setRepeats(false);

        Document doc = editor.getDocument();
        doc.addDocumentListener(new DocumentListener() {
            @Override
            public void documentChanged(DocumentEvent event) {
                scheduleRebuild();
            }
        }, this);

        editor.getScrollingModel().addVisibleAreaListener(new VisibleAreaListener() {
            @Override
            public void visibleAreaChanged(VisibleAreaEvent e) {
                repaint();
            }
        }, this);

        editor.getCaretModel().addCaretListener(new CaretListener() {
            @Override
            public void caretPositionChanged(CaretEvent event) {
                repaint();
            }
        }, this);

        editor.getSelectionModel().addSelectionListener(new SelectionListener() {
            @Override
            public void selectionChanged(SelectionEvent e) {
                repaint();
            }
        }, this);

        editor.getFoldingModel().addListener(new FoldingListener() {
            @Override
            public void onFoldProcessingEnd() {
                scheduleRebuild();
            }
        }, this);

        MarkupModelListener markupListener = new MarkupModelListener() {
            @Override
            public void afterAdded(RangeHighlighterEx highlighter) {
                if (highlighter.getErrorStripeMarkColor(editor.getColorsScheme()) != null) repaint();
            }

            @Override
            public void afterRemoved(RangeHighlighterEx highlighter) {
                repaint();
            }

            @Override
            public void attributesChanged(RangeHighlighterEx highlighter, boolean renderersChanged, boolean fontStyleOrColorChanged) {
                if (fontStyleOrColorChanged) repaint();
            }
        };
        editor.getMarkupModel().addMarkupModelListener(this, markupListener);
        editor.getFilteredDocumentMarkupModel().addMarkupModelListener(this, markupListener);

        ApplicationManager.getApplication()
                .getMessageBus()
                .connect(this)
                .subscribe(EditorColorsManager.TOPIC, (EditorColorsListener) scheme -> {
                    dirty = true;
                    repaint();
                });

        this.settingsListener = () -> SwingUtilities.invokeLater(() -> {
            if (disposed) return;
            updatePreferredSize();
            dirty = true;
            revalidate();
            repaint();
        });
        MinimapSettings.addListener(settingsListener);

        MouseAdapter mouse = new MouseAdapter() {
            @Override
            public void mouseEntered(MouseEvent e) {
                hovered = true;
                hoverY = e.getY();
                repaint();
            }

            @Override
            public void mouseExited(MouseEvent e) {
                hovered = false;
                if (!dragging) hoverY = -1;
                repaint();
            }

            @Override
            public void mouseMoved(MouseEvent e) {
                hovered = true;
                hoverY = e.getY();
                repaint();
            }

            @Override
            public void mousePressed(MouseEvent e) {
                if (e.isPopupTrigger() || SwingUtilities.isRightMouseButton(e)) {
                    showContextMenu(e);
                    return;
                }
                if (!SwingUtilities.isLeftMouseButton(e)) return;
                MinimapLayout layout = currentLayout();
                if (layout == null) return;
                dragging = true;
                hoverY = e.getY();
                if (layout.inSlider(e.getY())) {
                    draggingSlider = true;
                    sliderGrabOffset = e.getY() - layout.sliderTop;
                } else {
                    draggingSlider = false;
                    scrollToClick(layout, e.getY());
                }
                repaint();
            }

            @Override
            public void mouseDragged(MouseEvent e) {
                if (!dragging) return;
                MinimapLayout layout = currentLayout();
                if (layout == null) return;
                hoverY = Math.max(0, Math.min(getHeight() - 1, e.getY()));
                if (draggingSlider) {
                    scrollToSliderTop(layout, e.getY() - sliderGrabOffset);
                } else {
                    scrollToClick(layout, e.getY());
                }
                repaint();
            }

            @Override
            public void mouseReleased(MouseEvent e) {
                if (e.isPopupTrigger()) {
                    showContextMenu(e);
                }
                dragging = false;
                draggingSlider = false;
                repaint();
            }

            @Override
            public void mouseWheelMoved(MouseWheelEvent e) {
                int delta = e.getUnitsToScroll() * editor.getLineHeight() * 2;
                int current = editor.getScrollingModel().getVerticalScrollOffset();
                editor.getScrollingModel().scrollVertically(Math.max(0, current + delta));
            }
        };
        addMouseListener(mouse);
        addMouseMotionListener(mouse);
        addMouseWheelListener(mouse);
    }

    void updatePreferredSize() {
        int width = MinimapSettings.isEnabled() ? MinimapSettings.getWidth() : 0;
        setVisible(MinimapSettings.isEnabled());
        setPreferredSize(new Dimension(width, 0));
        setMinimumSize(new Dimension(width, 0));
    }

    private void scheduleRebuild() {
        if (disposed) return;
        dirty = true;
        rebuildTimer.restart();
    }

    private int totalVisualLines() {
        Document doc = editor.getDocument();
        int docLines = Math.max(1, doc.getLineCount());
        int lastLine = Math.max(0, docLines - 1);
        VisualPosition vp = editor.logicalToVisualPosition(new LogicalPosition(lastLine, 0));
        return Math.max(1, vp.line + 1);
    }

    private MinimapLayout currentLayout() {
        if (disposed || editor.isDisposed()) return null;
        int h = getHeight();
        if (h <= 0) return null;
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int contentH = editor.getContentComponent().getHeight();
        return MinimapLayout.compute(
                totalVisualLines(),
                MinimapSettings.getLineStep(),
                h,
                scroll.getVerticalScrollOffset(),
                visible.height,
                contentH,
                editor.getLineHeight()
        );
    }

    private void scrollToClick(MinimapLayout layout, int mouseY) {
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int target = layout.clickToEditorScrollY(
                mouseY, visible.height, editor.getContentComponent().getHeight(), editor.getLineHeight()
        );
        scroll.disableAnimation();
        try {
            scroll.scrollVertically(target);
        } finally {
            scroll.enableAnimation();
        }
    }

    private void scrollToSliderTop(MinimapLayout layout, int desiredTop) {
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int target = layout.sliderTopToEditorScrollY(
                desiredTop, visible.height, editor.getContentComponent().getHeight(), editor.getLineHeight()
        );
        scroll.disableAnimation();
        try {
            scroll.scrollVertically(target);
        } finally {
            scroll.enableAnimation();
        }
    }

    @Override
    protected void paintComponent(Graphics g) {
        if (disposed || editor.isDisposed()) return;
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) return;

        MinimapLayout layout = currentLayout();
        if (layout == null) return;

        EditorColorsScheme scheme = editor.getColorsScheme();
        Color bg = scheme.getDefaultBackground();
        Color fg = scheme.getDefaultForeground();
        boolean dark = isDark(bg);
        Color mapBg = adjustShade(bg, dark ? 5 : -5);

        ensureRaster(layout, w, h, mapBg, fg);

        Graphics2D g2 = (Graphics2D) g.create();
        try {
            if (cachedImage != null) {
                g2.drawImage(cachedImage, 0, 0, null);
            } else {
                g2.setColor(mapBg);
                g2.fillRect(0, 0, w, h);
            }

            paintSelection(g2, layout, w, dark);
            paintCaretLine(g2, layout, w, fg, dark);
            paintErrorMarkers(g2, layout, w);
            paintViewportSlider(g2, layout, w, fg, dark);
            paintHoverGuide(g2, layout, w, mapBg, fg, dark);

            // Subtle inner hairline border separating the minimap from the code pane
            g2.setColor(withAlpha(fg, dark ? 24 : 28));
            int borderX = MinimapSettings.isRightSide() ? 0 : w - 1;
            g2.drawLine(borderX, 0, borderX, h);
        } finally {
            g2.dispose();
        }
    }

    private void ensureRaster(MinimapLayout layout, int w, int h, Color mapBg, Color fg) {
        Document doc = editor.getDocument();
        long stamp = doc.getModificationStamp();
        boolean syntax = MinimapSettings.isSyntaxColors();
        if (!dirty
                && cachedImage != null
                && cacheWidth == w
                && cacheHeight == h
                && cacheFirstLine == layout.firstVisibleLine
                && cacheLastLine == layout.lastVisibleLine
                && cacheMapScrollY == layout.mapScrollY
                && cacheLineStep == layout.lineStep
                && cacheSyntaxColors == syntax
                && cacheStamp == stamp) {
            return;
        }

        int lineCount = doc.getLineCount();
        CharSequence chars = doc.getCharsSequence();
        int sliceCount = Math.max(0, layout.lastVisibleLine - layout.firstVisibleLine + 1);
        List<MinimapRaster.LineData> slice = new ArrayList<>(sliceCount);
        var folding = editor.getFoldingModel();
        var highlighter = syntax ? editor.getHighlighter() : null;

        for (int visualLine = layout.firstVisibleLine; visualLine <= layout.lastVisibleLine; visualLine++) {
            LogicalPosition lp = editor.visualToLogicalPosition(new VisualPosition(visualLine, 0));
            if (lp.line < 0 || lp.line >= lineCount) {
                slice.add(new MinimapRaster.LineData("", List.of(), false));
                continue;
            }
            int lineStart = doc.getLineStartOffset(lp.line);
            int lineEnd = doc.getLineEndOffset(lp.line);
            int cappedEnd = Math.min(lineEnd, lineStart + 240);
            String lineText = cappedEnd > lineStart ? chars.subSequence(lineStart, cappedEnd).toString() : "";

            boolean folded = false;
            if (lineEnd > lineStart) {
                FoldRegion region = folding.getCollapsedRegionAtOffset(Math.max(lineStart, lineEnd - 1));
                if (region == null) {
                    region = folding.getCollapsedRegionAtOffset(lineEnd);
                }
                folded = region != null;
            }

            List<MinimapRaster.Span> spans = List.of();
            if (highlighter != null && cappedEnd > lineStart && !lineText.isBlank()) {
                spans = extractSpans(highlighter, lineStart, cappedEnd);
            }
            slice.add(new MinimapRaster.LineData(lineText, spans, folded));
        }

        int tabSize = editor.getSettings().getTabSize(editor.getProject());
        cachedImage = MinimapRaster.render(
                slice,
                layout.firstVisibleLine,
                w,
                h,
                layout.lineStep,
                layout.mapScrollY,
                tabSize,
                mapBg,
                fg,
                syntax
        );
        cacheWidth = w;
        cacheHeight = h;
        cacheFirstLine = layout.firstVisibleLine;
        cacheLastLine = layout.lastVisibleLine;
        cacheMapScrollY = layout.mapScrollY;
        cacheLineStep = layout.lineStep;
        cacheSyntaxColors = syntax;
        cacheStamp = stamp;
        dirty = false;
    }

    private static List<MinimapRaster.Span> extractSpans(
            com.intellij.openapi.editor.highlighter.EditorHighlighter highlighter,
            int lineStart,
            int lineEnd
    ) {
        List<MinimapRaster.Span> spans = new ArrayList<>();
        try {
            HighlighterIterator it = highlighter.createIterator(lineStart);
            while (!it.atEnd() && it.getStart() < lineEnd) {
                TextAttributes attrs = it.getTextAttributes();
                Color ink = attrs == null ? null : attrs.getForegroundColor();
                if (ink != null) {
                    int s = Math.max(0, it.getStart() - lineStart);
                    int e = Math.min(lineEnd - lineStart, it.getEnd() - lineStart);
                    if (e > s) {
                        spans.add(new MinimapRaster.Span(s, e, ink.getRGB()));
                    }
                }
                it.advance();
            }
        } catch (RuntimeException ignored) {
            // Fall back to default foreground while lexer catches up after edits.
        }
        return spans;
    }

    private void paintSelection(Graphics2D g2, MinimapLayout layout, int w, boolean dark) {
        var selection = editor.getSelectionModel();
        if (!selection.hasSelection()) return;
        int startLine = editor.offsetToVisualPosition(selection.getSelectionStart()).line;
        int endLine = editor.offsetToVisualPosition(selection.getSelectionEnd()).line;
        int y0 = Math.max(0, layout.lineToY(Math.min(startLine, endLine)));
        int y1 = Math.min(layout.panelHeight, layout.lineToY(Math.max(startLine, endLine) + 1));
        if (y1 <= y0) return;
        g2.setColor(dark ? new Color(110, 168, 254, 58) : new Color(36, 114, 214, 48));
        g2.fillRect(1, y0, w - 2, Math.max(layout.lineStep, y1 - y0));
    }

    private void paintCaretLine(Graphics2D g2, MinimapLayout layout, int w, Color fg, boolean dark) {
        int caretLine = editor.getCaretModel().getVisualPosition().line;
        int y = layout.lineToY(caretLine);
        if (y + layout.lineStep < 0 || y >= layout.panelHeight) return;
        g2.setColor(withAlpha(fg, dark ? 34 : 28));
        g2.fillRect(1, y, w - 2, Math.max(2, layout.lineStep));
    }

    private void paintErrorMarkers(Graphics2D g2, MinimapLayout layout, int w) {
        Document doc = editor.getDocument();
        int textLen = doc.getTextLength();
        if (textLen <= 0) return;
        paintHighlighterMarks(g2, layout, w, textLen, editor.getMarkupModel().getAllHighlighters());
        paintHighlighterMarks(g2, layout, w, textLen, editor.getFilteredDocumentMarkupModel().getAllHighlighters());
    }

    private void paintHighlighterMarks(
            Graphics2D g2,
            MinimapLayout layout,
            int w,
            int textLen,
            RangeHighlighter[] highlighters
    ) {
        if (highlighters == null || highlighters.length == 0) return;
        int drawn = 0;
        for (RangeHighlighter rh : highlighters) {
            if (drawn > 250) break;
            if (!rh.isValid()) continue;
            Color mark = rh.getErrorStripeMarkColor(editor.getColorsScheme());
            if (mark == null) continue;
            int offset = Math.max(0, Math.min(textLen, rh.getStartOffset()));
            int vLine = editor.offsetToVisualPosition(offset).line;
            if (vLine < layout.firstVisibleLine || vLine > layout.lastVisibleLine) continue;
            int y = layout.lineToY(vLine);
            if (y < 0 || y >= layout.panelHeight) continue;
            g2.setColor(withAlpha(mark, 200));
            g2.fillRect(w - 5, y, 4, Math.max(2, layout.lineStep));
            g2.setColor(withAlpha(mark, 44));
            g2.fillRect(1, y, w - 6, Math.max(2, layout.lineStep));
            drawn++;
        }
    }

    private void paintViewportSlider(Graphics2D g2, MinimapLayout layout, int w, Color fg, boolean dark) {
        int fillAlpha = dragging ? (dark ? 52 : 44) : (hovered ? (dark ? 36 : 30) : (dark ? 22 : 18));
        int borderAlpha = dragging ? (dark ? 115 : 95) : (hovered ? (dark ? 78 : 65) : (dark ? 42 : 36));
        g2.setColor(withAlpha(fg, fillAlpha));
        g2.fillRect(1, layout.sliderTop, w - 2, layout.sliderHeight);
        g2.setColor(withAlpha(fg, borderAlpha));
        g2.drawLine(1, layout.sliderTop, w - 2, layout.sliderTop);
        g2.drawLine(1, layout.sliderTop + layout.sliderHeight - 1, w - 2, layout.sliderTop + layout.sliderHeight - 1);
    }

    private void paintHoverGuide(Graphics2D g2, MinimapLayout layout, int w, Color mapBg, Color fg, boolean dark) {
        if (!hovered || hoverY < 0 || hoverY >= layout.panelHeight) return;
        int vLine = layout.yToLine(hoverY);
        int lineY = layout.lineToY(vLine);
        g2.setColor(withAlpha(fg, dark ? 44 : 36));
        g2.fillRect(1, lineY, w - 2, Math.max(2, layout.lineStep));

        if (!MinimapSettings.isLineBadge()) return;
        LogicalPosition logical = editor.visualToLogicalPosition(new VisualPosition(vLine, 0));
        String badge = "L " + (logical.line + 1);
        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g2.setFont(BADGE_FONT);
        FontMetrics fm = g2.getFontMetrics();
        int bw = fm.stringWidth(badge) + 10;
        int bh = fm.getHeight() + 4;
        int bx = Math.max(4, w - bw - 6);
        int by = Math.max(4, Math.min(layout.panelHeight - bh - 4, hoverY - bh / 2));

        g2.setColor(withAlpha(adjustShade(mapBg, dark ? 22 : -22), 235));
        g2.fillRoundRect(bx, by, bw, bh, 8, 8);
        g2.setColor(withAlpha(fg, 80));
        g2.drawRoundRect(bx, by, bw, bh, 8, 8);
        g2.setColor(fg);
        g2.drawString(badge, bx + 5, by + fm.getAscent() + 2);
    }

    private void showContextMenu(MouseEvent e) {
        JPopupMenu menu = new JPopupMenu();

        JMenu widthMenu = new JMenu("Minimap Width");
        addRadio(widthMenu, "Compact (84 px)", MinimapSettings.getWidth() == 84, () -> MinimapSettings.setWidth(84));
        addRadio(widthMenu, "Normal (112 px)", MinimapSettings.getWidth() == 112, () -> MinimapSettings.setWidth(112));
        addRadio(widthMenu, "Wide (148 px)", MinimapSettings.getWidth() == 148, () -> MinimapSettings.setWidth(148));
        menu.add(widthMenu);

        JMenu densityMenu = new JMenu("Line Density");
        addRadio(densityMenu, "Compact (2 px)", MinimapSettings.getLineStep() == 2, () -> MinimapSettings.setLineStep(2));
        addRadio(densityMenu, "Balanced (3 px)", MinimapSettings.getLineStep() == 3, () -> MinimapSettings.setLineStep(3));
        addRadio(densityMenu, "Large (4 px)", MinimapSettings.getLineStep() == 4, () -> MinimapSettings.setLineStep(4));
        menu.add(densityMenu);

        JMenu sideMenu = new JMenu("Position");
        addRadio(sideMenu, "Right Side", MinimapSettings.isRightSide(), () -> MinimapSettings.setRightSide(true));
        addRadio(sideMenu, "Left Side", !MinimapSettings.isRightSide(), () -> MinimapSettings.setRightSide(false));
        menu.add(sideMenu);

        menu.addSeparator();

        JCheckBoxMenuItem syntaxItem = new JCheckBoxMenuItem("Syntax Colors", MinimapSettings.isSyntaxColors());
        syntaxItem.addActionListener(ev -> MinimapSettings.setSyntaxColors(syntaxItem.isSelected()));
        menu.add(syntaxItem);

        JCheckBoxMenuItem badgeItem = new JCheckBoxMenuItem("Hover Line Number", MinimapSettings.isLineBadge());
        badgeItem.addActionListener(ev -> MinimapSettings.setLineBadge(badgeItem.isSelected()));
        menu.add(badgeItem);

        menu.addSeparator();

        JMenuItem hideItem = new JMenuItem("Hide Let Minimap");
        hideItem.addActionListener(ev -> MinimapSettings.setEnabled(false));
        menu.add(hideItem);

        menu.show(this, e.getX(), e.getY());
    }

    private static void addRadio(JMenu parent, String label, boolean selected, Runnable action) {
        JRadioButtonMenuItem item = new JRadioButtonMenuItem(label, selected);
        item.addActionListener(ev -> action.run());
        parent.add(item);
    }

    private static boolean isDark(Color c) {
        int lum = (2126 * c.getRed() + 7152 * c.getGreen() + 722 * c.getBlue()) / 10000;
        return lum < 128;
    }

    private static Color adjustShade(Color c, int delta) {
        int r = Math.max(0, Math.min(255, c.getRed() + delta));
        int g = Math.max(0, Math.min(255, c.getGreen() + delta));
        int b = Math.max(0, Math.min(255, c.getBlue() + delta));
        return new Color(r, g, b);
    }

    private static Color withAlpha(Color c, int alpha) {
        return new Color(c.getRed(), c.getGreen(), c.getBlue(), Math.max(0, Math.min(255, alpha)));
    }

    @Override
    public void dispose() {
        if (disposed) return;
        disposed = true;
        rebuildTimer.stop();
        MinimapSettings.removeListener(settingsListener);
        cachedImage = null;
    }

    public void shutdown() {
        Disposer.dispose(this);
    }
}
