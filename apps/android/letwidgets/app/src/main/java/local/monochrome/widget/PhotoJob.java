package local.monochrome.widget;

import android.app.job.*;
import android.content.*;

public class PhotoJob extends JobService {
    private static final int ID=204;
    static void schedule(Context c) {
        if(PhotoWidget.ids(c).length==0 || PhotoStore.prefs(c).getLong("interval",3600000L)==0) {cancel(c);return;}
        JobScheduler scheduler=c.getSystemService(JobScheduler.class);
        if(scheduler.getPendingJob(ID)==null) scheduler.schedule(new JobInfo.Builder(ID,new ComponentName(c,PhotoJob.class)).setPeriodic(15*60000L).setPersisted(true).build());
    }
    static void cancel(Context c) { c.getSystemService(JobScheduler.class).cancel(ID); }
    @Override public boolean onStartJob(JobParameters params) {
        PhotoWidget.WORK.execute(() -> { try {PhotoWidget.renderAll(this,true);} finally {jobFinished(params,false);} }); return true;
    }
    @Override public boolean onStopJob(JobParameters params) {return true;}
}
