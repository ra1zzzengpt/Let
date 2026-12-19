package dev.let.replay;

import java.awt.image.BufferedImage;
import java.awt.image.DataBufferByte;
import java.io.*;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.function.IntConsumer;

/** Stream BGR frames to a local encoder; never publish an incomplete video. */
public final class Mp4 {
    private volatile Process encoder;
    private volatile boolean cancelled;

    public void cancel() {
        cancelled = true;
        Process p = encoder;
        if (p != null) p.destroyForcibly();
    }

    public void encode(TypingMovie movie, Path destination, int width, IntConsumer progress) throws IOException, InterruptedException {
        if (width != 1280 && width != 1920) throw new IllegalArgumentException("Choose 720p or 1080p.");
        int height = width * 9 / 16;
        Path temp = Files.createTempFile(destination.toAbsolutePath().getParent(), ".let-replay-", ".mp4");
        try {
            String ffmpeg = System.getenv().getOrDefault("LET_FFMPEG", "ffmpeg");
            encoder = new ProcessBuilder(ffmpeg, "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                    "-s", width + "x" + height, "-framerate", Integer.toString(TypingMovie.FPS), "-i", "pipe:0",
                    "-an", "-c:v", "libx264", "-threads", "4", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", temp.toString()).redirectError(ProcessBuilder.Redirect.DISCARD).start();
            var image = new BufferedImage(width, height, BufferedImage.TYPE_3BYTE_BGR);
            byte[] buffer = ((DataBufferByte) image.getRaster().getDataBuffer()).getData();
            int last = -1;
            try (OutputStream out = encoder.getOutputStream()) {
                for (int i = 0; i < movie.frames(); i++) {
                    if (cancelled) throw new CancellationException();
                    movie.paint(image, i);
                    out.write(buffer);
                    int percent = i * 100 / movie.frames();
                    if (last != percent) progress.accept(last = percent);
                }
            }
            if (!encoder.waitFor(60, TimeUnit.SECONDS) || encoder.exitValue() != 0 || Files.size(temp) == 0)
                throw new IOException("MP4 encoding failed. Check FFmpeg with libx264 and free disk space.");
            if (cancelled) throw new CancellationException();
            Files.move(temp, destination, StandardCopyOption.REPLACE_EXISTING);
            progress.accept(100);
        } finally {
            if (encoder != null && encoder.isAlive()) {
                encoder.destroyForcibly();
                encoder.waitFor(5, TimeUnit.SECONDS);
            }
            Files.deleteIfExists(temp);
        }
    }
}
