package local.monochrome.widget;
import android.app.job.*;
import android.content.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
public class WeatherJob extends JobService {
    private static final int PERIODIC=3201,MANUAL=3202;
    private static final ExecutorService WORK=Executors.newSingleThreadExecutor();
    private final ConcurrentHashMap<Integer,Task> tasks=new ConcurrentHashMap<>();
    private static class Task {final AtomicBoolean stopped=new AtomicBoolean();Future<?> future;}
    static void schedule(Context c) {
        JobScheduler scheduler=c.getSystemService(JobScheduler.class);
        if(WeatherWidget.ids(c).length==0){scheduler.cancel(PERIODIC);scheduler.cancel(MANUAL);return;}
        if(scheduler.getPendingJob(PERIODIC)==null)scheduler.schedule(new JobInfo.Builder(PERIODIC,new ComponentName(c,WeatherJob.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(30*60*1000L).setPersisted(true).build());
    }
    static synchronized boolean request(Context c) {
        long now=android.os.SystemClock.elapsedRealtime();long last=WeatherData.prefs(c).getLong("lastRequest",-60000);
        if(now>=last && now-last<15000)return false;
        int result=c.getSystemService(JobScheduler.class).schedule(new JobInfo.Builder(MANUAL,new ComponentName(c,WeatherJob.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build());
        if(result==JobScheduler.RESULT_SUCCESS)WeatherData.prefs(c).edit().putLong("lastRequest",now).apply();return result==JobScheduler.RESULT_SUCCESS;
    }
    @Override public boolean onStartJob(JobParameters params) {
        Task task=new Task();tasks.put(params.getJobId(),task);
        task.future=WORK.submit(()->{try{if(!task.stopped.get())WeatherData.refresh(getApplicationContext());}finally{new android.os.Handler(getMainLooper()).post(()->{if(tasks.remove(params.getJobId(),task)&&!task.stopped.get())jobFinished(params,false);});}});return true;
    }
    @Override public boolean onStopJob(JobParameters params){Task task=tasks.remove(params.getJobId());if(task!=null){task.stopped.set(true);if(task.future!=null)task.future.cancel(true);}return true;}
    @Override public void onDestroy(){for(Task task:tasks.values()){task.stopped.set(true);if(task.future!=null)task.future.cancel(true);}tasks.clear();super.onDestroy();}
}
