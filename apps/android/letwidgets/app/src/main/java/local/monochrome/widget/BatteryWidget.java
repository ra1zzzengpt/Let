package local.monochrome.widget;

import android.app.PendingIntent;
import android.content.*;
import android.os.BatteryManager;
import android.provider.Settings;
import android.view.View;
import android.widget.RemoteViews;

public class BatteryWidget extends SizedWidget {
    @Override RemoteViews views(Context c,int id,int w,int h){
        BatteryManager battery=c.getSystemService(BatteryManager.class);
        int level=battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
        boolean charging=battery.isCharging();
        String value=level>=0 && level<=100?level+"%":"—";
        RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.battery);
        String caption=android.os.Build.MODEL+(charging?" · Charging":"");
        v.setTextViewText(R.id.battery_label,caption);
        v.setViewVisibility(R.id.battery_label,h>=94?View.VISIBLE:View.GONE);
        v.setProgressBar(R.id.charge_level,100,Math.max(0,level),false);
        v.setImageViewResource(R.id.battery_icon,charging?R.drawable.ic_bolt:R.drawable.ic_phone);
        v.setTextViewText(R.id.percentage,value);
        v.setContentDescription(R.id.battery_root,caption+", "+value);
        Intent settings=new Intent(Intent.ACTION_POWER_USAGE_SUMMARY);
        if(settings.resolveActivity(c.getPackageManager())==null)settings=new Intent(Settings.ACTION_BATTERY_SAVER_SETTINGS);
        v.setOnClickPendingIntent(R.id.battery_root,PendingIntent.getActivity(c,id,settings,PendingIntent.FLAG_IMMUTABLE));
        return v;
    }
}
