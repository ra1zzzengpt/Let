package local.monochrome.widget;
import android.app.Activity;
import android.graphics.Color;
import android.os.Build;
import android.view.*;
import android.widget.*;
final class PhotoUi {
    static int dp(Activity a,int n) {return Math.round(n*a.getResources().getDisplayMetrics().density);}
    static LinearLayout root(Activity a) {
        LinearLayout root=new LinearLayout(a); root.setOrientation(1); root.setBackgroundColor(Color.rgb(20,20,20));
        root.setPadding(dp(a,24),dp(a,24),dp(a,24),dp(a,24)); a.setContentView(root);
        if(Build.VERSION.SDK_INT>=30) {a.getWindow().setDecorFitsSystemWindows(false);root.setOnApplyWindowInsetsListener((v,insets) -> {
            android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.ime());
            root.setPadding(dp(a,24)+bars.left,dp(a,16)+bars.top,dp(a,24)+bars.right,dp(a,16)+bars.bottom);return insets;});}
        return root;
    }
    static TextView text(Activity a,LinearLayout root,String value,int size) {TextView t=new TextView(a);t.setText(value);t.setTextSize(size);t.setTextColor(Color.rgb(230,230,230));t.setPadding(0,dp(a,12),0,dp(a,12));root.addView(t);return t;}
    static Button button(Activity a,LinearLayout root,String title,View.OnClickListener action) {
        Button b=new Button(a);b.setText(title);b.setAllCaps(false);b.setTextColor(Color.rgb(240,240,240));b.setTextSize(15);b.setMinHeight(dp(a,48));b.setBackgroundResource(R.drawable.button_bg);b.setOnClickListener(action);
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(root.getOrientation()==LinearLayout.HORIZONTAL?0:-1,-2,root.getOrientation()==LinearLayout.HORIZONTAL?1:0);lp.setMargins(dp(a,2),dp(a,5),dp(a,2),dp(a,5));root.addView(b,lp);return b;
    }
}
