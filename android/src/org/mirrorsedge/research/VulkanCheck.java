package org.mirrorsedge.research;

import android.app.Service;
import android.content.Intent;
import android.os.*;
import android.system.Os;
import android.util.Log;

/** Keep driver loading out of the game process until this probe has succeeded. */
public final class VulkanCheck extends Service {
    private static native String checkDriver();
    private static native int framebufferSamples();
    private final HandlerThread worker = new HandlerThread("Vulkan check");

    @Override public void onCreate() {
        super.onCreate();
        worker.start();
    }

    @Override public IBinder onBind(Intent intent) {
        Handler handler = new Handler(worker.getLooper(), request -> {
            Bundle result = new Bundle();
            try {
                System.loadLibrary("mepcjni");
                Bundle config = request.getData();
                for (String key : new String[] {"ME_GPU_DRIVER_DIR", "ME_GPU_DRIVER_LIB", "TU_DEBUG"}) {
                    String value = config.getString(key);
                    if (value == null) Os.unsetenv(key);
                    else Os.setenv(key, value, true);
                }
                Os.setenv("ME_NATIVE_LIB_DIR", getApplicationInfo().nativeLibraryDir, true);
                result.putString("error", checkDriver());
                result.putInt("sampleMask", framebufferSamples());
            } catch (Exception | LinkageError e) {
                Log.e("me_pc", "Vulkan check failed", e);
                result.putString("error", e.toString());
            }
            Message reply = Message.obtain();
            reply.setData(result);
            try { request.replyTo.send(reply); }
            catch (RemoteException ignored) { /* Activity closed. */ }
            return true;
        });
        return new Messenger(handler).getBinder();
    }

    @Override public void onDestroy() {
        worker.quitSafely();
        super.onDestroy();
    }
}
