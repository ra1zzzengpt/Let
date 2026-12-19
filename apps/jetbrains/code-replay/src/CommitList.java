package dev.let.replay;

import dev.let.shared.Git;
import java.util.*;
import javax.swing.table.AbstractTableModel;

/** Git supplies newest first. Filtering never changes selection or movie order. */
public final class CommitList extends AbstractTableModel {
    private static final String[] HEADERS = {"", "Commit", "Date", "Author", "Message"};
    private List<Git.Commit> history = List.of();
    private List<Git.Commit> visible = List.of();
    private final Set<String> selected = new HashSet<>();
    private String query = "";

    public void load(List<Git.Commit> commits) {
        history = List.copyOf(commits);
        selected.clear();
        filter(query);
    }
    public void filter(String text) {
        query = text.strip().toLowerCase(Locale.ROOT);
        visible = history.stream().filter(c -> (c.hash() + " " + c.date() + " " + c.author() + " " + c.subject())
                .toLowerCase(Locale.ROOT).contains(query)).toList();
        fireTableDataChanged();
    }
    public List<Git.Commit> selection() {
        return history.reversed().stream().filter(c -> selected.contains(c.hash())).toList();
    }
    public int hiddenCount() {
        return selected.size() - (int) visible.stream().filter(c -> selected.contains(c.hash())).count();
    }
    public void clear() { selected.clear(); fireTableDataChanged(); }
    public void addVisible(int count) {
        visible.stream().limit(count).forEach(c -> selected.add(c.hash()));
        fireTableDataChanged();
    }
    public Git.Commit at(int row) { return visible.get(row); }
    @Override public int getRowCount() { return visible.size(); }
    @Override public int getColumnCount() { return HEADERS.length; }
    @Override public String getColumnName(int col) { return HEADERS[col]; }
    @Override public Class<?> getColumnClass(int col) { return col == 0 ? Boolean.class : String.class; }
    @Override public boolean isCellEditable(int row, int col) { return col == 0; }
    @Override public Object getValueAt(int row, int col) {
        Git.Commit c = visible.get(row);
        return switch (col) {
            case 0 -> selected.contains(c.hash());
            case 1 -> c.shortId();
            case 2 -> c.date();
            case 3 -> c.author();
            default -> c.subject();
        };
    }
    @Override public void setValueAt(Object value, int row, int col) {
        String hash = visible.get(row).hash();
        if (Boolean.TRUE.equals(value)) selected.add(hash); else selected.remove(hash);
        fireTableCellUpdated(row, 0);
    }
}
