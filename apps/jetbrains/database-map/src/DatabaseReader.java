package dev.let.dbmap;

import com.intellij.database.model.*;
import com.intellij.database.psi.*;
import com.intellij.database.util.DasUtil;
import com.intellij.openapi.progress.ProgressManager;
import com.intellij.openapi.project.Project;
import java.util.*;
import static dev.let.dbmap.Schema.*;

/** Called in a cancellable IDE read action. Only metadata already known to Database Tools is used. */
final class DatabaseReader {
    record Source(String id, String name) {
        @Override public String toString() { return name; }
    }
    record Result(List<Source> sources, Source current, List<Scope> scopes, Scope scope, Schema model, boolean loading) {}

    private static Id id(DasTable table) {
        return new Id(new Scope(DasUtil.getCatalog(table), DasUtil.getSchema(table)), table.getName());
    }

    static Result read(Project project, String sourceId, Scope scope) {
        var facade = DbPsiFacade.getInstance(project);
        var sources = facade.getDataSources().stream().map(s -> new Source(s.getUniqueId(), s.getName()))
                .sorted(Comparator.comparing(Source::name, String.CASE_INSENSITIVE_ORDER)).toList();
        Source current = sources.stream().filter(s -> s.id.equals(sourceId)).findFirst()
                .orElse(sources.isEmpty() ? null : sources.getFirst());
        var source = current == null ? null : facade.findDataSource(current.id);
        if (source == null) return new Result(sources, current, List.of(), null, resolve(List.of(), List.of(), false), false);
        var byScope = userTables(DasUtil.getTables(source), source.getDbms().isPostgres());
        var scopes = byScope.keySet().stream().sorted(Comparator.comparing(Scope::toString)).toList();
        if (!byScope.containsKey(scope)) scope = null;
        var selected = scope == null ? byScope.values().stream().flatMap(List::stream).toList() : byScope.get(scope);
        return new Result(sources, current, scopes, scope, snapshot(selected), source.isLoading());
    }

    static Map<Scope, List<DasTable>> userTables(Iterable<? extends DasTable> tables, boolean postgres) {
        var byScope = new LinkedHashMap<Scope, List<DasTable>>();
        for (var table : tables) {
            ProgressManager.checkCanceled();
            if (table.isSystem() || table.getKind() != ObjectKind.TABLE) continue;
            Scope scope = id(table).scope();
            // Database Tools may report pg_catalog tables as ordinary tables. PostgreSQL
            // reserves pg_ for schema names, not for tables in application schemas.
            if (postgres && (scope.schema().startsWith("pg_") || scope.schema().equals("information_schema"))) continue;
            byScope.computeIfAbsent(scope, k -> new ArrayList<>()).add(table);
        }
        return byScope;
    }

    private static String orDefault(String part, String fallback) {
        return part == null || part.isEmpty() ? fallback : part;
    }

    static Schema snapshot(List<DasTable> selected) {
        var tables = new ArrayList<Table>();
        var links = new ArrayList<Link>();
        int fields = 0;
        boolean truncated = false;
        outer: for (var table : selected) {
            ProgressManager.checkCanceled();
            if (tables.size() >= 600) {
                truncated = true;
                break;
            }
            Id owner = id(table);
            Set<String> primary = new HashSet<>(), foreign = new HashSet<>();
            var pk = DasUtil.getPrimaryKey(table);
            if (pk != null) pk.getColumnsRef().names().forEach(primary::add);
            for (var fk : DasUtil.getForeignKeys(table)) {
                var target = fk.getRefTable();
                var ref = target == null ? new Id(new Scope(
                        orDefault(fk.getRefTableCatalog(), owner.scope().catalog()),
                        orDefault(fk.getRefTableSchema(), owner.scope().schema())), fk.getRefTableName())
                        : id(target);
                // The two MultiRefs are in constraint order, not physical column order.
                var referenced = fk.getRefColumns();
                if (referenced.size() == 0 && target != null) {
                    var implicit = DasUtil.getPrimaryKey(target);
                    if (implicit != null) referenced = implicit.getColumnsRef();
                }
                var columns = referenced.names().iterator();
                for (String name : fk.getColumnsRef().names()) {
                    if (links.size() >= 6000) { truncated = true; break outer; }
                    foreign.add(name);
                    links.add(new Link(new End(owner, name), new End(ref, columns.hasNext() ? columns.next() : null)));
                }
            }
            var columns = new ArrayList<Column>();
            for (var column : DasUtil.getColumns(table)) {
                if (++fields > 18000) { truncated = true; break outer; }
                var type = column.getDasType();
                String name = column.getName();
                columns.add(new Column(name, type == null ? "" : type.getSpecification(),
                        primary.contains(name), foreign.contains(name), column.isNotNull()));
            }
            tables.add(new Table(owner, List.copyOf(columns)));
        }
        return resolve(tables, links, truncated);
    }
}
