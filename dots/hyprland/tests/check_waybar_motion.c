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

int main(int argc, char **argv) {
    if (!gtk_init_check(&argc, &argv)) return 77;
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
