package com.koubry.lune;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;

/** Now and then, with the app closed: fetch what is coming up, and take a newer version. */
public final class Keep extends JobService {
    private static final int OFTEN = 1, SOON = 2;

    static void plan(Context c) {
        JobScheduler jobs = c.getSystemService(JobScheduler.class);
        if (jobs.getPendingJob(OFTEN) == null) {
            jobs.schedule(new JobInfo.Builder(OFTEN, new ComponentName(c, Keep.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPeriodic(8 * 3600_000L).setPersisted(true).build());
        }
    }
    /** A newer version is there: take it once the app has been away for a little. */
    static void soon(Context c) {
        c.getSystemService(JobScheduler.class).schedule(new JobInfo.Builder(SOON, new ComponentName(c, Keep.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setMinimumLatency(20_000).setOverrideDeadline(3600_000).build());
    }
    static void notNow(Context c) { c.getSystemService(JobScheduler.class).cancel(SOON); }

    private Thread work;

    @Override public boolean onStartJob(JobParameters what) {
        work = new Thread(() -> {
            try {
                Tv tv = Tv.of(this);
                if (what.getJobId() == OFTEN && tv.linked()) {
                    tv.fetchNews();
                    for (int i = 0; i < 30 && tv.wantsNews(); i++) Thread.sleep(500);
                }
                Updater.quietly(this);
            } catch (InterruptedException e) {
                return;
            }
            jobFinished(what, false);
        }, "lune-keep");
        work.start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters what) { if (work != null) work.interrupt(); return what.getJobId() == SOON; }
}
