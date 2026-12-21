/* Standalone offscreen widget, fake click; never send input to the user's bar. */
#include "../tools/waybar_motion.c"

static void spin(gint64 micros) {
    gint64 end = g_get_monotonic_time()+micros;
    while (g_get_monotonic_time() < end) {
        while (gtk_events_pending()) gtk_main_iteration();
        g_usleep(1000);
    }
}

static GBytes *snapshot(GtkWidget *widget, int from) {
    int w = gtk_widget_get_allocated_width(widget), h = gtk_widget_get_allocated_height(widget);
    cairo_surface_t *surface = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, w-from, h);
    cairo_t *cr = cairo_create(surface);
    cairo_translate(cr, -from, 0);
    gtk_widget_draw(widget, cr);
    cairo_surface_flush(surface);
    GBytes *bytes = g_bytes_new(cairo_image_surface_get_data(surface), cairo_image_surface_get_stride(surface)*h);
    cairo_destroy(cr);
    cairo_surface_destroy(surface);
    return bytes;
}

static double background(GtkWidget *label) {
    GtkStyleContext *style = gtk_widget_get_style_context(label);
    g_autoptr(GdkRGBA) color = NULL;
    gtk_style_context_get(style, gtk_style_context_get_state(style), "background-color", &color, NULL);
    return color->red * color->alpha;
}

static void check_hover(void) {
    g_autofree char *dir = g_path_get_dirname(__FILE__);
    g_autofree char *path = g_build_filename(dir, "../config/waybar/style.css", NULL);
    g_autoptr(GtkCssProvider) css = gtk_css_provider_new();
    g_assert_true(gtk_css_provider_load_from_path(css, path, NULL));
    GtkWidget *win = gtk_offscreen_window_new(), *box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    GtkWidget *label = gtk_label_new("test");
    gtk_widget_set_name(win, "waybar");
    gtk_container_add(GTK_CONTAINER(win), box);
    gtk_container_add(GTK_CONTAINER(box), label);
    GtkStyleContext *style = gtk_widget_get_style_context(label);
    gtk_style_context_add_provider(style, GTK_STYLE_PROVIDER(css), GTK_STYLE_PROVIDER_PRIORITY_USER);
    gtk_style_context_add_class(style, "module");
    g_object_set(gtk_widget_get_settings(label), "gtk-enable-animations", FALSE, NULL);
    gtk_widget_show_all(win);
    static const char *names[] = {"custom-keys", "custom-vpn", "custom-wireless-battery"};
    for (size_t i=0; i<G_N_ELEMENTS(names); i++) {
        gtk_widget_set_name(label, names[i]);
        if (i == 2) gtk_style_context_add_class(style, "critical");
        g_assert_cmpfloat(background(label), ==, 0);
        if (i) gtk_style_context_add_class(style, "connected");
        double rest = background(label);
        if (i) g_assert_cmpfloat(rest, >, 0);
        /* Waybar 0.16 marks the box, not the label, for custom modules. */
        gtk_widget_set_state_flags(box, GTK_STATE_FLAG_PRELIGHT, FALSE);
        g_assert_cmpfloat(background(label), >, rest);
        gtk_widget_unset_state_flags(box, GTK_STATE_FLAG_PRELIGHT);
        g_assert_cmpfloat(background(label), ==, rest);
        gtk_style_context_remove_class(style, "connected");
    }
    gtk_widget_destroy(win);
}

static void check_clock(void) {
    GtkWidget *win = gtk_offscreen_window_new(), *box = gtk_event_box_new();
    GtkWidget *label = gtk_label_new("09:59");
    gtk_widget_set_name(label, "clock");
    gtk_style_context_add_class(gtk_widget_get_style_context(label), "time");
    gtk_container_add(GTK_CONTAINER(win), box);
    gtk_container_add(GTK_CONTAINER(box), label);
    gtk_widget_show_all(win);
    mapped(box, NULL);
    spin(50000);
    Pulse *pulse = g_object_get_data(G_OBJECT(label), KEY);
    g_assert_nonnull(pulse);
    GdkEvent *event = gdk_event_new(GDK_BUTTON_PRESS);
    event->button.button = 1;
    event->button.window = g_object_ref(gtk_widget_get_window(box));
    gtk_widget_event(box, event); /* reduced motion */
    g_assert_false(pulse->draw);
    g_object_set(gtk_widget_get_settings(label), "gtk-enable-animations", TRUE, NULL);
    g_autoptr(GBytes) before = snapshot(label, 0);
    gtk_widget_event(box, event);
    g_assert_true(pulse->draw != 0);
    pulse->phase = .1;
    g_autoptr(GBytes) first = snapshot(label, 0);
    pulse->phase = .3;
    g_autoptr(GBytes) second = snapshot(label, 0);
    g_assert_false(g_bytes_equal(first, before));
    g_assert_false(g_bytes_equal(first, second));
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)), ==, "09:59");
    gtk_label_set_text(GTK_LABEL(label), "10:00");
    gtk_widget_event(box, event);
    spin(DURATION_US + 60000);
    g_assert_false(pulse->draw);
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)), ==, "10:00");
    gdk_event_free(event);
    gtk_widget_destroy(win);
}

static void check_power(void) {
    GtkWidget *win = gtk_offscreen_window_new(), *box = gtk_event_box_new();
    GtkWidget *label = gtk_label_new("");
    gtk_widget_set_name(label, "custom-power");
    gtk_widget_set_size_request(label, 36, 36);
    gtk_container_add(GTK_CONTAINER(win), box);
    gtk_container_add(GTK_CONTAINER(box), label);
    gtk_widget_show_all(win);
    mapped(box, NULL);
    spin(50000);
    Pulse *pulse = g_object_get_data(G_OBJECT(label), KEY);
    g_assert_nonnull(pulse);
    g_assert_cmpint(pulse->effect, ==, POWER);
    GdkEvent *event = gdk_event_new(GDK_BUTTON_PRESS);
    event->button.window = g_object_ref(gtk_widget_get_window(box));
    event->button.button = 1;
    g_autoptr(GBytes) before = snapshot(label, 0);
    gtk_widget_event(box, event);
    spin(70000);
    g_autoptr(GBytes) pressed = snapshot(label, 0);
    g_assert_false(g_bytes_equal(before, pressed));
    spin(240000);
    g_assert_false(pulse->draw);
    g_autoptr(GBytes) after = snapshot(label, 0);
    g_assert_true(g_bytes_equal(before, after));
    gdk_event_free(event);
    gtk_widget_destroy(win);
}

int main(int argc, char **argv) {
    if (!gtk_init_check(&argc, &argv)) return 77;
    check_hover();
    check_clock();
    check_power();
    GtkWidget *win = gtk_offscreen_window_new(), *box = gtk_event_box_new();
    GtkWidget *label = gtk_label_new("  42%");
    gtk_widget_set_name(label, "cpu");
    gtk_widget_set_size_request(label,120,40);
    g_object_set(gtk_widget_get_settings(label), "gtk-enable-animations", TRUE, NULL);
    gtk_container_add(GTK_CONTAINER(win),box);
    gtk_container_add(GTK_CONTAINER(box),label);
    gtk_widget_show_all(win);
    mapped(box, NULL);
    spin(50000);
    Pulse *pulse = g_object_get_data(G_OBJECT(label), KEY);
    g_assert_nonnull(pulse);
    g_assert_false(pulse->draw);
    GdkEvent *event = gdk_event_new(GDK_BUTTON_PRESS);
    event->button.window = g_object_ref(gtk_widget_get_window(box));
    event->button.button = 3;
    gtk_widget_event(box, event);
    g_assert_false(pulse->draw);
    g_autoptr(GBytes) before = snapshot(label,0), suffix = snapshot(label,60);
    event->button.button = 1;
    gtk_widget_event(box, event);
    g_assert_true(pulse->draw != 0);
    spin(130000);
    g_autoptr(GBytes) middle = snapshot(label,0), numbers = snapshot(label,60);
    g_assert_false(g_bytes_equal(before,middle));
    g_assert_true(g_bytes_equal(suffix,numbers));
    spin(DURATION_US);
    g_assert_false(pulse->draw);
    g_autoptr(GBytes) after = snapshot(label,0);
    g_assert_true(g_bytes_equal(before,after));
    gtk_widget_event(box,event);
    gtk_widget_destroy(win);
    gdk_event_free(event);
    spin(30000);
    return 0;
}
