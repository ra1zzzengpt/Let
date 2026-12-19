package local.monochrome.widget;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.BitmapFactory;
import android.net.Uri;
import java.io.*;
import java.util.*;
import java.util.zip.*;

/** Originals stay private; the picker grants access only to selected files. */
final class PhotoStore {
    static final java.util.concurrent.ExecutorService IO = java.util.concurrent.Executors.newSingleThreadExecutor();
    static final Object LOCK = new Object();
    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("photos", 0); }
    static File directory(Context c) { File f = new File(c.getFilesDir(), "photos"); f.mkdirs(); return f; }
    static List<File> files(Context c) {
        File[] list = directory(c).listFiles((dir, name) -> name.matches("[0-9a-f-]+\\.(jpg|png|webp|heic|gif|img)"));
        List<File> result = new ArrayList<>();
        if (list != null) Collections.addAll(result, list);
        Collections.sort(result, (a,b) -> a.getName().compareTo(b.getName()));
        return result;
    }
    static File find(Context c, String name) {
        for (File f : files(c)) if (f.getName().equals(name)) return f;
        return null;
    }
    static void add(Context c, Uri uri) throws IOException {
        {
            String mime = c.getContentResolver().getType(uri);
            String ext = "image/jpeg".equals(mime) ? "jpg" : "image/png".equals(mime) ? "png" :
                "image/webp".equals(mime) ? "webp" : "image/gif".equals(mime) ? "gif" :
                "image/heic".equals(mime) || "image/heif".equals(mime) ? "heic" : "img";
            File tmp = File.createTempFile("import-", ".tmp", directory(c));
            try {
                try (InputStream in = c.getContentResolver().openInputStream(uri); OutputStream out = new FileOutputStream(tmp)) {
                    if (in == null) throw new IOException("Cannot open image");
                    byte[] buf = new byte[65536]; long size = 0; int n;
                    while ((n = in.read(buf)) != -1) { size += n; if (size > 100L*1024*1024) throw new IOException("Image exceeds 100 MB"); out.write(buf,0,n); }
                }
                commit(c,tmp,ext);
            } finally { tmp.delete(); }
        }
    }
    static void commit(Context c,File tmp,String ext) throws IOException {
        BitmapFactory.Options o = new BitmapFactory.Options(); o.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(tmp.toString(), o);
        if (o.outWidth <= 0 || o.outHeight <= 0) throw new IOException("Unsupported image");
        // Time prefix preserves selection order; UUID prevents collisions.
        synchronized (LOCK) {
            long stamp = System.currentTimeMillis();
            List<File> existing = files(c);
            if (!existing.isEmpty()) {
                try { stamp = Math.max(stamp, Long.parseLong(existing.get(existing.size()-1).getName().split("-")[0],16)+1); }
                catch (NumberFormatException ignored) { }
            }
            File target = new File(directory(c), Long.toHexString(stamp) + "-" + UUID.randomUUID() + "." + ext);
            if (!tmp.renameTo(target)) throw new IOException("Cannot save image");
        }
    }
    static void export(Context c, Uri destination) throws IOException {
        {
            List<File> files = files(c);
            if (files.isEmpty()) throw new IOException("No photos to export");
            OutputStream stream = c.getContentResolver().openOutputStream(destination, "wt");
            if (stream == null) throw new IOException("Cannot create archive");
            try (ZipOutputStream zip = new ZipOutputStream(stream)) {
                byte[] buffer = new byte[65536];
                for (File file : files) {
                    zip.putNextEntry(new ZipEntry(file.getName()));
                    try (InputStream in = new FileInputStream(file)) { int n; while ((n=in.read(buffer)) != -1) zip.write(buffer,0,n); }
                    zip.closeEntry();
                }
            }
        }
    }
}
