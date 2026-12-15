/* Waybar CFFI v2. Attach to this bar's GTK labels, not to global input.
 * No event source or timer runs between button presses. */
#include <gtk/gtk.h>
#include <json-glib/json-glib.h>
#include <math.h>
#include <string.h>

typedef struct wbcffi_module Module;
typedef struct {
    Module *obj;
    const char *waybar_version;
    GtkContainer *(*get_root_widget)(Module *);
    void (*queue_update)(Module *);
} InitInfo;
const size_t wbcffi_version = 2;

#define DURATION_US 360000
#define KEY "let-icon-motion"
typedef enum { POP, RING, SPIN, JUMP, CHARGE } Effect;
typedef struct {
    gint64 start;
    double phase;
    Effect effect;
    gulong draw;
} Pulse;

static gboolean enabled(GtkWidget *widget) {
    gboolean active;
    g_object_get(gtk_widget_get_settings(widget), "gtk-enable-animations", &active, NULL);
    if (!active) return FALSE;
    g_autofree char *path = g_build_filename(g_get_user_state_dir(), "homelet", "system.json", NULL);
    g_autoptr(JsonParser) parser = json_parser_new();
    if (!json_parser_load_from_file(parser, path, NULL)) return TRUE;
    JsonNode *root = json_parser_get_root(parser);
    if (!root || !JSON_NODE_HOLDS_OBJECT(root)) return TRUE;
    return json_object_get_boolean_member_with_default(json_node_get_object(root), "animations", TRUE);
}

/* Use the actual shaped layout (including markup and icon fallback font).
 * Paint the suffix in its normal position, transform only the initial glyph. */
static gboolean paint(GtkWidget *widget, cairo_t *cr, Pulse *pulse) {
    GtkLabel *label = GTK_LABEL(widget);
    PangoLayout *layout = gtk_label_get_layout(label);
    const char *text = pango_layout_get_text(layout);
    if (!*text || g_unichar_isalnum(g_utf8_get_char(text))) return FALSE;
    int x, y;
    gtk_label_get_layout_offsets(label, &x, &y);
    PangoRectangle first;
    pango_layout_index_to_pos(layout, 0, &first);
    if (first.width <= 0) return FALSE;
    double width = gtk_widget_get_allocated_width(widget);
    double height = gtk_widget_get_allocated_height(widget);
    double split = x + (first.x + first.width)/(double)PANGO_SCALE;
    double cx = split - first.width/(2.0*PANGO_SCALE), cy = height*.5;
    double t = pulse->phase, s = sin(G_PI*t);
    double right = *g_utf8_next_char(text) ? split + 1 : width;
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    gtk_render_background(style, cr, 0, 0, width, height);
    gtk_render_frame(style, cr, 0, 0, width, height);
    if (right < width) {
        cairo_save(cr);
        cairo_rectangle(cr, right, 0, width-right, height);
        cairo_clip(cr);
        gtk_render_layout(style, cr, x, y, layout);
        cairo_restore(cr);
    }
    cairo_save(cr);
    cairo_translate(cr, cx, cy);
    switch (pulse->effect) {
        case SPIN: cairo_rotate(cr, 2*G_PI*t*t*(3-2*t)); break;
        case RING: cairo_rotate(cr, .5*sin(5*G_PI*t)*s); break;
        case JUMP: cairo_translate(cr, 0, -4*s + 1.5*sin(2*G_PI*t)); break;
        case CHARGE: cairo_scale(cr, 1+.08*s, 1+.35*s); break;
        case POP: cairo_scale(cr, 1+.17*s, 1+.17*s); break;
    }
    cairo_translate(cr, -cx, -cy);
    cairo_rectangle(cr, 0, 0, right, height);
    cairo_clip(cr);
    gtk_render_layout(style, cr, x, y, layout);
    cairo_restore(cr);
    if (pulse->effect == POP) {
        GdkRGBA color;
        gtk_style_context_get_color(style, gtk_style_context_get_state(style), &color);
        color.alpha *= .75*s;
        gdk_cairo_set_source_rgba(cr, &color);
        cairo_set_line_width(cr, 1.5);
        cairo_arc(cr, cx, cy, 6+9*t, 0, 2*G_PI);
        cairo_stroke(cr);
    }
    return TRUE;
}

static gboolean tick(GtkWidget *widget, GdkFrameClock *clock, gpointer user) {
    Pulse *pulse = user;
    pulse->phase = (gdk_frame_clock_get_frame_time(clock)-pulse->start)/(double)DURATION_US;
    gtk_widget_queue_draw(widget);
    if (pulse->phase < 1) return G_SOURCE_CONTINUE;
    g_signal_handler_disconnect(widget, pulse->draw);
    pulse->draw = 0;
    return G_SOURCE_REMOVE;
}

static gboolean press(GtkWidget *box, GdkEvent *event, GtkWidget *label) {
    (void)box;
    if (event->type != GDK_BUTTON_PRESS || event->button.button != 1 || !enabled(label)) return FALSE;
    GdkFrameClock *clock = gtk_widget_get_frame_clock(label);
    if (!clock) return FALSE;
    Pulse *pulse = g_object_get_data(G_OBJECT(label), KEY);
    pulse->start = gdk_frame_clock_get_frame_time(clock);
    pulse->phase = 0;
    if (!pulse->draw) {
        pulse->draw = g_signal_connect(label, "draw", G_CALLBACK(paint), pulse);
        gtk_widget_add_tick_callback(label, tick, pulse, NULL);
    }
    return FALSE; /* Preserve Waybar's own click, scroll and tooltip handlers. */
}

static void bind_label(GtkWidget *widget, gpointer unused) {
    if (GTK_IS_CONTAINER(widget)) {
        gtk_container_foreach(GTK_CONTAINER(widget), bind_label, unused);
        return;
    }
    if (!GTK_IS_LABEL(widget) || g_object_get_data(G_OBJECT(widget), KEY)) return;
    GtkWidget *parent = gtk_widget_get_ancestor(widget, GTK_TYPE_EVENT_BOX);
    if (!parent) return;
    const char *name = gtk_widget_get_name(widget);
    static const struct { const char *name; Effect effect; } effects[] = {
        {"custom-notifications",RING}, {"bluetooth",RING}, {"custom-github",JUMP},
        {"custom-ssh",JUMP}, {"custom-activity",JUMP}, {"custom-weather",JUMP},
        {"cpu",JUMP}, {"memory",JUMP}, {"custom-media-control",POP}, {"custom-vpn",RING},
        {"backlight",SPIN}, {"custom-power",SPIN}, {"battery",CHARGE},
        {"pulseaudio",POP}, {"network",POP}
    };
    for (size_t i=0; i<G_N_ELEMENTS(effects); i++) {
        if (strcmp(name, effects[i].name)) continue;
        Pulse *pulse = g_new0(Pulse,1);
        pulse->effect = effects[i].effect;
        g_object_set_data_full(G_OBJECT(widget), KEY, pulse, g_free);
        g_signal_connect_object(parent, "event", G_CALLBACK(press), widget, 0);
        break;
    }
}

static void mapped(GtkWidget *root, gpointer unused) {
    bind_label(gtk_widget_get_toplevel(root), unused);
}

void *wbcffi_init(const InitInfo *info, const void *entries, size_t count) {
    (void)entries; (void)count;
    GtkWidget *root = GTK_WIDGET(info->get_root_widget(info->obj));
    g_signal_connect(root, "map", G_CALLBACK(mapped), NULL);
    return root;
}

void wbcffi_deinit(void *instance) { (void)instance; }
