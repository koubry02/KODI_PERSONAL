package com.koubry.lune;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;

/** Now and then, with the app closed: fetch what is coming up. */
public final class Keep extends JobService {
    private static final int OFTEN = 1;

    static void plan(Context c) {
        JobScheduler jobs = c.getSystemService(JobScheduler.class);
        jobs.cancel(2);         // 1.9 and 1.10 installed new versions with it
        if (jobs.getPendingJob(OFTEN) == null) {
            jobs.schedule(new JobInfo.Builder(OFTEN, new ComponentName(c, Keep.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPeriodic(8 * 3600_000L).setPersisted(true).build());
        }
    }

    private Thread work;

    @Override public boolean onStartJob(JobParameters what) {
        work = new Thread(() -> {
            try {
                Tv tv = Tv.of(this);
                if (tv.linked()) {
                    tv.fetchNews();
                    for (int i = 0; i < 30 && tv.wantsNews(); i++) Thread.sleep(500);
                }
            } catch (InterruptedException e) {
                return;
            }
            jobFinished(what, false);
        }, "lune-keep");
        work.start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters what) { if (work != null) work.interrupt(); return false; }
}
