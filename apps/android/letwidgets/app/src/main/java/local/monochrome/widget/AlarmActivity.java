package local.monochrome.widget;
import android.app.Activity;
import android.content.*;
import android.os.Bundle;
import android.provider.AlarmClock;
import android.widget.Toast;
/** An invisible fallback handler, never the clock settings screen. */
public class AlarmActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        try {startActivity(new Intent(AlarmClock.ACTION_SHOW_ALARMS));}
        catch(ActivityNotFoundException e) {Toast.makeText(this,"No alarm app is installed",Toast.LENGTH_SHORT).show();}
        finish();
    }
}
