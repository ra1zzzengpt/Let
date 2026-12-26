package local.monochrome.widget;

import android.app.*;
import android.content.*;
import android.text.format.DateFormat;
import android.view.View;
import android.widget.RemoteViews;
import java.util.Locale;

public class DigitalWidget extends SizedWidget {
    static void date(RemoteViews v,int id){
        String pattern=DateFormat.getBestDateTimePattern(Locale.getDefault(),"EEEMMMd");
        v.setCharSequence(id,"setFormat12Hour",pattern);
        v.setCharSequence(id,"setFormat24Hour",pattern);
    }
    @Override RemoteViews views(Context c,int id,int w,int h){
        RemoteViews v=new RemoteViews(c.getPackageName(),h>w*1.06?R.layout.stacked:R.layout.digital);
        date(v,R.id.digital_date);
        v.setViewVisibility(R.id.digital_date,h>=65?View.VISIBLE:View.GONE);
        AlarmManager.AlarmClockInfo alarm=c.getSystemService(AlarmManager.class).getNextAlarmClock();
        if(alarm!=null && h>=114){
            String pattern=DateFormat.getBestDateTimePattern(Locale.getDefault(),DateFormat.is24HourFormat(c)?"EEEHm":"EEEhm");
            v.setTextViewText(R.id.next_alarm,"⏰  "+DateFormat.format(pattern,alarm.getTriggerTime()));
            v.setViewVisibility(R.id.next_alarm,View.VISIBLE);
        }else v.setViewVisibility(R.id.next_alarm,View.GONE);
        v.setOnClickPendingIntent(R.id.time_root,PendingIntent.getActivity(c,id,new Intent(c,AlarmActivity.class),PendingIntent.FLAG_IMMUTABLE));
        return v;
    }
}
