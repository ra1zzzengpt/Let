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

#define DURATION_US 420000
#define KEY "let-icon-motion"
typedef enum {
    ROULETTE, CALENDAR, WEATHER, CPU, MEMORY, POWER, LOGO, CODE, PLAY, TRACK,
    SCAN, CAT, ACTIVITY, KEYCAP, LANGUAGE, LOCK, SIGNAL, PAIR, HEADSET, SPEAKER,
    SUN, CHARGE, RECORD, BELL, WORKSPACE
} Effect;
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

/* Shape a temporary clock face. Never write the animation into Waybar's label:
 * a minute change mid-spin must still win, and the allocation stays fixed. */
static void scramble(char *text, double t) {
    int step = (int)(t * 15), digit = 0;
    for (char *p = text; *p; p++) {
        if (!g_ascii_isdigit(*p)) continue;
        if (step < MIN(14, 8 + 2*digit))
            *p = '0' + (*p-'0' + 1 + (step*5 + digit*7) % 9) % 10;
        digit++;
    }
}

/* Motion in local coordinates around the icon (or the whole text label).
 * All curves settle at the original transform. */
static void transform(cairo_t *cr, Effect effect, double t) {
    double s = sin(G_PI*t), wave = sin(2*G_PI*t), beat = fabs(wave);
    switch (effect) {
        case BELL:     cairo_rotate(cr, .6*sin(5*G_PI*t)*s); break;
        case SUN:      cairo_rotate(cr, 2*G_PI*t*t*(3-2*t)); cairo_scale(cr, 1+.2*s, 1+.2*s); break;
        case WEATHER:  cairo_translate(cr, 3*wave, -3*s); cairo_rotate(cr, .24*wave); break;
        case CAT:      cairo_translate(cr, 0, 2*sin(3*G_PI*t)-4*s); cairo_rotate(cr, -.3*wave); break;
        case CPU:      cairo_scale(cr, 1+.28*beat, 1+.28*beat); break;
        case MEMORY:   cairo_translate(cr, 0, -3*s); cairo_scale(cr, 1+.14*s, 1-.22*s); break;
        case ACTIVITY: cairo_translate(cr, 0, -2*s); cairo_scale(cr, 1, 1+.55*s); break;
        case KEYCAP:   cairo_translate(cr, 0, 3*beat); cairo_scale(cr, 1+.1*beat, 1-.25*beat); break;
        case LOCK:     cairo_translate(cr, 0, -4*s); cairo_rotate(cr, .3*sin(6*G_PI*t)*s); break;
        case HEADSET:  cairo_rotate(cr, .4*wave); cairo_translate(cr, 0, -2*beat); break;
        case SPEAKER:  cairo_scale(cr, 1+.2*beat, 1+.15*beat); break;
        case CHARGE:   cairo_scale(cr, 1+.22*s, 1+.07*s); break;
        case POWER: {
            /* Depress the whole key, then spring gently back into place. */
            double depth = s*(.48 + .72*cos(G_PI*t));
            cairo_translate(cr, 0, 1.4*depth);
            cairo_scale(cr, 1-.09*depth, 1-.13*depth);
            break;
        }
        case PLAY:     cairo_translate(cr, 3*s, 0); cairo_scale(cr, 1-.3*wave, 1+.15*wave); break;
        case TRACK:    cairo_translate(cr, -3*wave, -2*s); break;
        case LANGUAGE: cairo_scale(cr, MAX(.04, fabs(cos(G_PI*t))), 1+.15*s); break;
        case WORKSPACE: cairo_scale(cr, 1-.17*s, 1-.17*s); break;
        case CODE:     cairo_scale(cr, 1+.35*s, 1-.18*s); break;
        case RECORD:   cairo_scale(cr, 1+.65*s, 1+.65*s); break;
        case LOGO:     cairo_rotate(cr, .36*wave); cairo_scale(cr, 1-.16*s, 1-.16*s); break;
        default: break;
    }
}

/* Small accents use the current theme's foreground, not a second icon font. */
static void accent(cairo_t *cr, GtkStyleContext *style, Effect effect, double t, double width) {
    GdkRGBA color;
    gtk_style_context_get_color(style, gtk_style_context_get_state(style), &color);
    color.alpha *= .85*sin(G_PI*t);
    gdk_cairo_set_source_rgba(cr, &color);
    cairo_set_line_width(cr, 1.4);
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
    switch (effect) {
        case SIGNAL:
            for (int i=0; i<2; i++) {
                cairo_new_sub_path(cr);
                cairo_arc(cr, 0, 1, 6+4*t+3*i, -2.32, -.82);
            }
            break;
        case PAIR:
            cairo_rotate(cr, G_PI*t);
            for (int i=-1; i<=1; i+=2) {
                cairo_arc(cr, i*8, 0, 1.6, 0, 2*G_PI);
                cairo_fill(cr);
            }
            break;
        case SPEAKER: cairo_arc(cr, 0, 0, 6+3*t, -.67, .67); break;
        case CHARGE:
            cairo_move_to(cr, -6, 8); cairo_line_to(cr, -6+12*t, 8); break;
        case MEMORY:
            for (int i=0; i<2; i++) {
                cairo_move_to(cr, -4, 5+i*3); cairo_line_to(cr, 4, 5+i*3);
            }
            break;
        case SCAN:
            cairo_move_to(cr, (t-.5)*(width-12), -8);
            cairo_rel_line_to(cr, 0, 16); break;
        case TRACK:
            for (int i=-3; i<=3; i++) {
                cairo_move_to(cr, i*3, 11);
                cairo_rel_line_to(cr, 0, -3-2*sin(4*G_PI*t+i));
            }
            break;
        default: return;
    }
    cairo_stroke(cr);
}

static gboolean paint(GtkWidget *widget, cairo_t *cr, Pulse *pulse) {
    GtkLabel *label = GTK_LABEL(widget);
    PangoLayout *layout = gtk_label_get_layout(label);
    const char *text = pango_layout_get_text(layout);
    if (!*text) return FALSE;
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    double width = gtk_widget_get_allocated_width(widget), height = gtk_widget_get_allocated_height(widget);
    double cx = width/2, cy = height/2, right = width, t = pulse->phase;
    Effect effect = pulse->effect;
    int x, y;
    gtk_label_get_layout_offsets(label, &x, &y);
    if (effect == LOGO || effect == POWER) {
        /* Settings uses an SVG background on an otherwise empty label. */
        cairo_translate(cr, cx, cy);
        transform(cr, effect, t);
        cairo_translate(cr, -cx, -cy);
    }
    gtk_render_background(style, cr, 0, 0, width, height);
    gtk_render_frame(style, cr, 0, 0, width, height);
    if (effect == LOGO) return TRUE;
    if (effect == POWER) {
        gtk_render_layout(style, cr, x, y, layout);
        return TRUE;
    }
    if (effect == ROULETTE) {
        g_autofree char *digits = g_strdup(text);
        g_autoptr(PangoLayout) face = pango_layout_copy(layout);
        scramble(digits, t);
        pango_layout_set_text(face, digits, -1);
        gtk_render_layout(style, cr, x, y, face);
        return TRUE;
    }
    if (effect == CALENDAR) {
        double offset = height*t*t*(3-2*t);
        gtk_render_layout(style, cr, x, y-offset, layout);
        gtk_render_layout(style, cr, x, y+height-offset, layout);
        return TRUE;
    }
    /* Preserve shaped markup, icon fallback fonts and stationary readings. */
    gboolean whole = effect == TRACK || effect == LANGUAGE || effect == CODE || effect == SCAN || effect == WORKSPACE;
    if (!whole && *g_utf8_next_char(text)) {
        PangoRectangle first;
        pango_layout_index_to_pos(layout, 0, &first);
        right = x + (first.x + first.width)/(double)PANGO_SCALE + 1;
        cx = right - 1 - first.width/(2.0*PANGO_SCALE);
        cairo_save(cr);
        cairo_rectangle(cr, right, 0, width-right, height);
        cairo_clip(cr);
        gtk_render_layout(style, cr, x, y, layout);
        cairo_restore(cr);
    }
    cairo_translate(cr, cx, cy);
    cairo_save(cr);
    transform(cr, effect, t);
    cairo_translate(cr, -cx, -cy);
    cairo_rectangle(cr, 0, 0, right, height);
    cairo_clip(cr);
    gtk_render_layout(style, cr, x, y, layout);
    cairo_restore(cr);
    accent(cr, style, effect, t, width);
    return TRUE;
}

static gboolean tick(GtkWidget *widget, GdkFrameClock *clock, gpointer user) {
    Pulse *pulse = user;
    double duration = pulse->effect == POWER ? 230000 : DURATION_US;
    pulse->phase = (gdk_frame_clock_get_frame_time(clock)-pulse->start)/duration;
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
    if (g_pattern_match_simple("custom-ws?", name)) name = "custom-ws";
    static const struct { const char *name; Effect effect; } effects[] = {
        {"custom-power", POWER}, {"custom-settings", LOGO}, {"custom-ws", WORKSPACE}, {"custom-session", CODE},
        {"custom-media-control", PLAY}, {"custom-media-title", TRACK},
        {"clock", ROULETTE}, {"custom-weather", WEATHER}, {"cpu", CPU}, {"memory", MEMORY},
        {"custom-ssh", SCAN}, {"custom-github", CAT}, {"custom-activity", ACTIVITY},
        {"custom-keys", KEYCAP}, {"language", LANGUAGE}, {"custom-vpn", LOCK},
        {"network", SIGNAL}, {"bluetooth", PAIR}, {"custom-wireless-battery", HEADSET},
        {"pulseaudio", SPEAKER}, {"backlight", SUN}, {"battery", CHARGE},
        {"custom-recording", RECORD}, {"custom-notifications", BELL}
    };
    for (size_t i=0; i<G_N_ELEMENTS(effects); i++) {
        if (strcmp(name, effects[i].name)) continue;
        Pulse *pulse = g_new0(Pulse,1);
        pulse->effect = effects[i].effect;
        if (pulse->effect == ROULETTE && gtk_style_context_has_class(gtk_widget_get_style_context(widget), "date"))
            pulse->effect = CALENDAR;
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
