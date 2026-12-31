package org.mirrorsedge.research;

public final class RunnerApplication extends android.app.Application {
    @Override public void onCreate() {
        super.onCreate();
        Tr.init(this);
    }
}
