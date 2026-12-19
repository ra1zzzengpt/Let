package local.monochrome.widget;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.Toast;

/** Activity PendingIntents allow the widget to open permission settings without background launch restrictions. */
public class ModeActionActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (state == null) {
            String action = getIntent().getAction();
            if ("DEV".equals(action) || "LIFE".equals(action)) {
                if (!ModeController.hasAccess(this)) {
                    Toast.makeText(this, "Allow Do Not Disturb access, then tap Code or Life again.", Toast.LENGTH_LONG).show();
                    startActivity(new Intent(this, MainActivity.class));
                } else {
                    try {
                        boolean dev = "DEV".equals(action);
                        ModeController.apply(this, dev);
                        Toast.makeText(this, dev ? "Code mode enabled" : "Code mode off. Notification interruptions allowed.", Toast.LENGTH_SHORT).show();
                        if (!dev) {
                            // Android applies Zen changes asynchronously. Avoid mistaking our own
                            // rule's old state for a different active mode immediately after Life.
                            new android.os.Handler().postDelayed(new Runnable() {
                                int attempts;
                                public void run() {
                                    ModeWidget.render(ModeActionActivity.this);
                                    if (ModeController.lifeActive(ModeActionActivity.this)) { finish(); return; }
                                    if (++attempts < 4) { new android.os.Handler().postDelayed(this, 300); return; }
                                    Toast.makeText(ModeActionActivity.this, "Another Android mode is still active. Turn it off in Modes settings.", Toast.LENGTH_LONG).show();
                                    try { startActivity(new Intent("android.settings.ZEN_MODE_SETTINGS")); }
                                    catch (RuntimeException ignored) { startActivity(new Intent(Settings.ACTION_SETTINGS)); }
                                    finish();
                                }
                            }, 300);
                            return;
                        }
                    } catch (RuntimeException e) {
                        Toast.makeText(this, "Could not finish switching. Check access and try Life to stop notification suppression.", Toast.LENGTH_LONG).show();
                        startActivity(new Intent(this, MainActivity.class));
                    }
                }
            }
            ModeWidget.render(this);
        }
        finish();
    }
}
