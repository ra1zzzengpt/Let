package dev.let.dbmap;

import com.intellij.database.model.*;
import com.intellij.database.types.DasType;
import com.intellij.database.util.DasUtil;
import com.intellij.util.containers.JBIterable;
import javax.imageio.ImageIO;
import java.io.File;
import java.lang.reflect.*;
import java.util.*;
import static dev.let.dbmap.Schema.*;

public final class MapChecks {
    private static <T> T stub(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }
    private static DasColumn column(String name) {
        return stub(DasColumn.class, (p, method, args) -> switch (method.getName()) {
            case "getName" -> name;
            case "getDasType" -> stub(DasType.class, (t, m, a) -> "int");
            case "isNotNull" -> true;
            default -> throw new AssertionError(method);
        });
    }
    private static DasTable table(String namespace, List<DasColumn> columns, DasTable target) {
        return table(namespace, "users", columns, target);
    }
    private static DasTable table(String namespace, String name, List<DasColumn> columns, DasTable target) {
        var scope = stub(DasNamespace.class, (p, method, args) -> switch (method.getName()) {
            case "getName" -> namespace;
            case "getKind" -> ObjectKind.SCHEMA;
            case "getDasParent" -> null;
            default -> throw new AssertionError(method);
        });
        var key = stub(DasTableKey.class, (p, method, args) -> switch (method.getName()) {
            case "isPrimary" -> true;
            case "getColumnsRef" -> DasUtil.asRef(columns);
            default -> throw new AssertionError(method);
        });
        var fk = stub(DasForeignKey.class, (p, method, args) -> switch (method.getName()) {
            case "getRefTable" -> target;
            case "getColumnsRef" -> DasUtil.asRef(columns.reversed());
            case "getRefColumns" -> DasUtil.asRef(List.of(column("id"), column("org")));
            default -> throw new AssertionError(method);
        });
        return stub(DasTable.class, (p, method, args) -> switch (method.getName()) {
            case "getKind" -> ObjectKind.TABLE;
            case "isSystem" -> false;
            case "getName" -> name;
            case "getDasParent" -> scope;
            case "getDasChildren" -> args[0] == ObjectKind.KEY ? JBIterable.of(key)
                    : args[0] == ObjectKind.COLUMN ? JBIterable.from(columns)
                    : args[0] == ObjectKind.FOREIGN_KEY && target != null ? JBIterable.of(fk) : JBIterable.empty();
            default -> throw new AssertionError(method);
        });
    }
    private static void postgresCatalogs() {
        var tables = new ArrayList<DasTable>();
        for (int i = 0; i < 68; i++) tables.add(table("pg_catalog", "pg_test_" + i, List.of(), null));
        tables.add(table("public", List.of(column("id")), null));
        var grouped = DatabaseReader.userTables(tables, true);
        var scope = new Scope("", "public");
        assert grouped.keySet().equals(Set.of(scope));
        var schema = DatabaseReader.snapshot(grouped.get(scope));
        assert schema.tables().size() == 1 && schema.tables().getFirst().id().name().equals("users");

        var extra = List.of(table("pg_toast", "toast", List.of(), null),
                table("pg_temp_2", "scratch", List.of(), null),
                table("information_schema", "sql_features", List.of(), null),
                table("billing", "pg_transactions", List.of(column("id")), null));
        var filtered = DatabaseReader.userTables(extra, true);
        assert filtered.keySet().equals(Set.of(new Scope("", "billing")));
        assert DatabaseReader.userTables(extra, false).size() == 4;
    }
    private static void databaseTools() {
        var users = table("main", List.of(column("org"), column("id")), null);
        var other = table("auth", List.of(column("tenant"), column("uid")), users);
        var schema = DatabaseReader.snapshot(List.of(other, users));
        assert schema.tables().size() == 2;
        var col = schema.tables().getFirst().columns().getFirst();
        assert col.primary() && col.foreign() && col.required() && col.type().equals("int");
        assert schema.links().size() == 2;
        var edge = schema.links().getFirst();
        assert edge.from().id().toString().equals("auth.users");
        assert edge.to().id().toString().equals("main.users");
        assert edge.from().column().equals("uid") && edge.to().column().equals("id");
        var partial = DatabaseReader.snapshot(List.of(other));
        assert partial.links().isEmpty() && partial.unresolved() == 2;
    }

    private static Id id(String name) { return new Id(new Scope("shop", "public"), name); }
    private static Table fixture(String name, String... columns) {
        var fields = new ArrayList<Column>();
        for (String column : columns) {
            var spec = column.split(":");
            fields.add(new Column(spec[0], spec[1], spec[0].equals("id"), spec[0].endsWith("_id"), spec.length == 2));
        }
        return new Table(id(name), fields);
    }
    private static Link link(String from, String key, String to) {
        return new Link(new End(id(from), key), new End(id(to), "id"));
    }
    static Schema demo() {
        return resolve(List.of(
                fixture("customers", "id:uuid", "email:varchar(255)", "full_name:text", "created_at:timestamp"),
                fixture("orders", "id:uuid", "customer_id:uuid", "status:varchar(32)", "total:decimal(12,2)", "created_at:timestamp"),
                fixture("order_items", "id:bigint", "order_id:uuid", "product_id:uuid", "quantity:int", "unit_price:decimal(10,2)"),
                fixture("payments", "id:uuid", "order_id:uuid", "amount:decimal(12,2)", "paid_at:timestamp:?"),
                fixture("products", "id:uuid", "category_id:int", "sku:varchar(24)", "title:text", "price:decimal(10,2)"),
                fixture("categories", "id:int", "parent_id:int:?", "name:varchar(80)")),
                List.of(link("orders", "customer_id", "customers"), link("payments", "order_id", "orders"),
                        link("order_items", "order_id", "orders"), link("order_items", "product_id", "products"),
                        link("products", "category_id", "categories"), link("categories", "parent_id", "categories")), false);
    }
    public static void run() throws Exception {
        postgresCatalogs();
        databaseTools();
        var schema = demo();
        assert schema.filter("CUSTOMER", null).tables().size() == 2;
        assert schema.filter("", id("orders")).tables().size() == 4;
        assert schema.filter("", id("categories")).links().size() == 2;
        assert schema.filter("missing", null).tables().isEmpty();
        var map = new Diagram(schema);
        assert map.cards.size() == 6 && map.wires.size() == 6;
        for (var c : map.cards) {
            assert map.hit(c.x+40, c.y+20) == c;
            assert c.row(c.y+20) == -1 && c.row(c.center(2)) == 2;
            for (var b : map.cards) if (b != c) {
                assert Math.abs(c.x - b.x) >= Diagram.WIDTH || c.y >= b.y+b.height || b.y >= c.y+c.height;
            }
        }
        for (var w : map.wires) {
            var route = map.route(w);
            assert route.y1() == w.from().card().center(w.from().index());
            assert route.y2() == w.to().card().center(w.to().index());
            // A straight horizontal wire has zero height, so Rectangle2D.contains(rect) rejects it.
            var path = route.path().getBounds2D();
            assert map.bounds().contains(path.getMinX(), path.getMinY());
            assert map.bounds().contains(path.getMaxX(), path.getMaxY());
        }
        var edge = map.wires.getFirst();
        double previous = map.route(edge).y1();
        var snapshot = new Diagram(map);
        map.move(edge.from().card(), -1500, 100);
        assert snapshot.route(snapshot.wires.getFirst()).y1() == previous;
        assert map.route(edge).y1() == previous+100 && map.bounds().x < 0;
        map.arrange();
        assert map.route(edge).y1() == previous;
        var many = new ArrayList<Table>();
        var edges = new ArrayList<Link>();
        for (int i = 0; i < 600; i++) {
            many.add(fixture("t"+i, "id:int", "parent_id:int", "name:text"));
            if (i > 0) edges.add(link("t"+i, "parent_id", "t"+(i/3)));
        }
        var large = new Diagram(resolve(many, edges, false));
        assert large.wires.size() == 599;
        var bounds = large.bounds();
        for (var w : large.wires) {
            var path = large.route(w).path().getBounds2D();
            assert bounds.contains(path.getMinX(), path.getMinY());
            assert bounds.contains(path.getMaxX(), path.getMaxY());
        }
        for (boolean light : List.of(false, true)) {
            var image = new MapPainter(light).image(map);
            assert image.getWidth() <= 4096 && image.getHeight() <= 4096;
            var colors = new HashSet<Integer>();
            for (int y = 0; y < image.getHeight(); y+=4) for (int x = 0; x < image.getWidth(); x+=4) {
                int rgb = image.getRGB(x, y) & 0xffffff;
                assert rgb == (rgb & 255)*0x10101;
                colors.add(rgb);
            }
            assert colors.size() > 25;
            String preview = System.getenv("LET_DB_MAP_PREVIEW");
            if (!light && preview != null) ImageIO.write(image, "png", new File(preview));
        }
    }
}
