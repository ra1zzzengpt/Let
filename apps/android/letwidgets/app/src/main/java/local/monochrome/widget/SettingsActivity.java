package local.monochrome.widget;

import android.app.Activity;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

public class SettingsActivity extends Activity {
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20),dp(24),dp(20),dp(24)); root.setBackgroundColor(Color.rgb(18,18,18));
        scroll.addView(root); setContentView(scroll);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v,insets) -> {
                android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                root.setPadding(dp(20)+bars.left,dp(24)+bars.top,dp(20)+bars.right,dp(24)+bars.bottom); return insets;
            });
        }
        label(root,"Your LetWidgets",24);
        label(root,"These settings apply to all your widgets. Leave GitHub or server blank to disable that check. Dev / Life works independently.",14);
        UserConfig current = AppSettings.read(this).user;
        EditText username = field(root,"GitHub username",current.username,InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS,101);
        EditText host = field(root,"Server hostname or IP",current.host,InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI,102);
        EditText port = field(root,"TCP port",Integer.toString(current.port),InputType.TYPE_CLASS_NUMBER,103);
        label(root,"Use a host such as server.example.org or an IP address, without https://. No password is needed; the widget only checks the TCP connection.",14);
        Button save = new Button(this); save.setText("Save and refresh"); root.addView(save);
        save.setOnClickListener(v -> {
            try {
                UserConfig value = new UserConfig(username.getText().toString(),host.getText().toString(),port.getText().toString());
                AppSettings.save(this,value);
                Toast.makeText(this,"Settings saved",Toast.LENGTH_SHORT).show(); finish();
            } catch (IllegalArgumentException | IllegalStateException e) {
                Toast.makeText(this,e.getMessage(),Toast.LENGTH_LONG).show();
            }
        });
        Button cancel = new Button(this);cancel.setText("Cancel");root.addView(cancel);cancel.setOnClickListener(v -> finish());
    }
    private void label(LinearLayout root,String value,int size) {
        TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(Color.LTGRAY);t.setPadding(0,dp(12),0,dp(8));root.addView(t);
    }
    private EditText field(LinearLayout root,String name,String value,int type,int id) {
        label(root,name,15);EditText input=new EditText(this);input.setId(id);input.setInputType(type);input.setSingleLine(true);input.setText(value);root.addView(input);return input;
    }
}
