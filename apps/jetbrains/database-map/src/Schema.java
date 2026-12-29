package dev.let.dbmap;

import java.util.*;

/** A snapshot with no references to PSI, connections or credentials. */
record Schema(List<Table> tables, List<Link> links, int unresolved, boolean truncated) {
    record Scope(String catalog, String schema) {
        Scope {
            catalog = Objects.requireNonNullElse(catalog, "");
            schema = Objects.requireNonNullElse(schema, "");
        }
        @Override public String toString() {
            if (catalog.isEmpty()) return schema.isEmpty() ? "Default" : schema;
            return schema.isEmpty() ? catalog : catalog + "." + schema;
        }
    }
    record Id(Scope scope, String name) {
        @Override public String toString() { return scope + "." + name; }
    }
    record Column(String name, String type, boolean primary, boolean foreign, boolean required) {}
    record Table(Id id, List<Column> columns) {
        boolean matches(String query) {
            return contains(id.toString(), query) || columns.stream().anyMatch(c -> contains(c.name, query));
        }
    }
    record End(Id id, String column) {}
    record Link(End from, End to) {}

    static boolean contains(String value, String query) {
        return value.toLowerCase(Locale.ROOT).contains(query);
    }

    static Schema resolve(List<Table> tables, List<Link> candidates, boolean truncated) {
        // Never join on an unqualified table name, even if a schema is hidden.
        Set<End> fields = new HashSet<>();
        for (var table : tables) for (var col : table.columns) fields.add(new End(table.id, col.name));
        var links = candidates.stream().filter(e -> fields.contains(e.from) && fields.contains(e.to)).toList();
        var sorted = tables.stream().sorted(Comparator.comparing(t -> t.id.toString())).toList();
        return new Schema(sorted, links.stream().distinct().toList(), candidates.size() - links.size(), truncated);
    }

    Schema filter(String query, Id focus) {
        String q = query.strip().toLowerCase(Locale.ROOT);
        if (q.isEmpty() && focus == null) return this;
        Set<Id> ids = new HashSet<>();
        if (focus != null) {
            ids.add(focus);
            for (var link : links) {
                if (link.from.id.equals(focus)) ids.add(link.to.id);
                if (link.to.id.equals(focus)) ids.add(link.from.id);
            }
        } else {
            for (var table : tables) if (table.matches(q)) ids.add(table.id);
        }
        return new Schema(tables.stream().filter(t -> ids.contains(t.id)).toList(),
                links.stream().filter(e -> ids.contains(e.from.id) && ids.contains(e.to.id)).toList(),
                unresolved, truncated);
    }
}
