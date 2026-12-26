package local.let.island;

import android.content.ComponentName;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.media.MediaMetadata;
import android.media.session.*;
import android.os.SystemClock;
import java.util.List;
import static android.media.session.PlaybackState.*;

/** Follows Android's highest priority playing session, falling back to a paused one. */
final class Player extends MediaController.Callback {
    private final Context context;
    private final Runnable changed;
    private final MediaSessionManager manager;
    private final MediaSessionManager.OnActiveSessionsChangedListener listener = this::select;
    private final ComponentName listenerService;
    private MediaController current;
    private PlaybackState state;
    private String title, artist;
    private Drawable art;
    private long duration;
    private boolean watching;

    Player(Context context, Runnable changed) {
        this.context = context;
        this.changed = changed;
        manager = context.getSystemService(MediaSessionManager.class);
        listenerService = new ComponentName(context, Alerts.class);
    }

    void connect() {
        if (watching) return;
        try {
            manager.addOnActiveSessionsChangedListener(listener, listenerService);
            watching = true;
            select(manager.getActiveSessions(listenerService));
        } catch (SecurityException revoked) { disconnect(); }
    }

    void disconnect() {
        if (watching) manager.removeOnActiveSessionsChangedListener(listener);
        watching = false;
        bind(null);
    }

    private void select(List<MediaController> sessions) {
        if (!watching) return;
        MediaController best = null;
        for (MediaController controller : sessions) {
            PlaybackState playback = controller.getPlaybackState();
            if (playback == null) continue;
            if (playback.getState() == STATE_PLAYING || playback.getState() == STATE_BUFFERING) {
                best = controller;
                break;
            }
            if (best == null && playback.getState() == STATE_PAUSED) best = controller;
        }
        if (best != null && current != null && best.getSessionToken().equals(current.getSessionToken())) return;
        bind(best);
    }

    private void bind(MediaController controller) {
        if (current != null) current.unregisterCallback(this);
        current = controller;
        state = null;
        art = null;
        title = artist = null;
        if (current != null) {
            current.registerCallback(this);
            state = current.getPlaybackState();
            onMetadataChanged(current.getMetadata());
        } else changed.run();
    }

    @Override public void onSessionDestroyed() { bind(null); }

    @Override public void onPlaybackStateChanged(PlaybackState playback) {
        state = playback;
        changed.run();
    }

    @Override public void onMetadataChanged(MediaMetadata data) {
        if (current == null) return;
        title = context.getString(R.string.media);
        artist = current.getPackageName();
        art = null;
        duration = 0;
        if (data != null) {
            android.media.MediaDescription info = data.getDescription();
            if (info.getTitle() != null) title = info.getTitle().toString();
            if (info.getSubtitle() != null) artist = info.getSubtitle().toString();
            duration = data.getLong(MediaMetadata.METADATA_KEY_DURATION);
            Bitmap bitmap = info.getIconBitmap();
            if (bitmap != null && !bitmap.isRecycled()) {
                if (bitmap.getWidth() > 256 || bitmap.getHeight() > 256)
                    bitmap = Bitmap.createScaledBitmap(bitmap, 192, 192, true);
                art = new BitmapDrawable(context.getResources(), bitmap);
            }
        }
        changed.run();
    }

    Card card() {
        if (current == null || state == null) return null;
        boolean playing = state.getState() == STATE_PLAYING;
        if (!playing && state.getState() != STATE_PAUSED && state.getState() != STATE_BUFFERING) return null;
        long position = state.getPosition();
        if (playing && position >= 0 && state.getLastPositionUpdateTime() > 0)
            position += (long)((SystemClock.elapsedRealtime()-state.getLastPositionUpdateTime()) * state.getPlaybackSpeed());
        return new Card(Card.Kind.MEDIA, title, artist, art, playing, duration > 0 ? (float) position/duration : 0);
    }

    void action(Card.Action action) {
        if (current == null || state == null) return;
        MediaController.TransportControls controls = current.getTransportControls();
        switch (action) {
            case PREVIOUS: controls.skipToPrevious(); break;
            case NEXT: controls.skipToNext(); break;
            case TOGGLE:
                if (state.getState() == STATE_PLAYING) controls.pause(); else controls.play();
                break;
            default: break;
        }
    }
}
