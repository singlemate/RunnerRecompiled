package org.mirrorsedge.research;

import android.content.Context;
import android.view.MotionEvent;
import static android.view.MotionEvent.*;

/** Run on the Android UI thread with a real Context, without loading a game. */
public final class TouchPadTest {
    private static void send(TouchPad pad, int action, int... points) {
        int n = points.length / 3;
        PointerProperties[] props = new PointerProperties[n];
        PointerCoords[] coords = new PointerCoords[n];
        for (int i = 0; i < n; i++) {
            props[i] = new PointerProperties();
            props[i].id = points[i*3];
            props[i].toolType = TOOL_TYPE_FINGER;
            coords[i] = new PointerCoords();
            coords[i].x = points[i*3+1];
            coords[i].y = points[i*3+2];
        }
        long now = android.os.SystemClock.uptimeMillis();
        MotionEvent e = MotionEvent.obtain(now, now, action, n, props, coords, 0, 0, 1, 1, 0, 0,
            android.view.InputDevice.SOURCE_TOUCHSCREEN, 0);
        try { pad.onTouchEvent(e); } finally { e.recycle(); }
    }

    private static void check(boolean ok, String name) {
        if (!ok) throw new AssertionError(name);
    }

    public static void run(Context context) {
        GuestInput input = new GuestInput();
        TouchPad pad = new TouchPad(context, input);
        pad.layout(0, 0, 2000, 1000);
        send(pad, ACTION_DOWN, 7,200,800);
        send(pad, ACTION_MOVE, 7,200,600);
        for (int i = 0; i < 2000; i++)
            check(input.takeTouch()[4] == 32767, "stationary hold");
        send(pad, ACTION_POINTER_DOWN | (1 << ACTION_POINTER_INDEX_SHIFT), 7,200,600, 3,1600,800);
        send(pad, ACTION_MOVE, 3,1800,800, 7,200,600);
        int[] s = input.takeTouch();
        check(s[4] == 32767 && s[5] == 32767, "pointer reordering");
        for (int i = 0; i < 2000; i++) {
            send(pad, ACTION_MOVE, 7,200,600, 3,(i % 2 == 0 ? 1400 : 1800),800);
            s = input.takeTouch();
            check(s[4] == 32767 && s[5] == (i % 2 == 0 ? -32767 : 32767), "run and pan");
        }
        pad.layout(0, 0, 2000, 960);
        send(pad, ACTION_MOVE, 3,1400,800, 7,200,920);
        s = input.takeTouch();
        check(s[4] == -32767 && s[5] == -32767, "both sticks after resize");
        send(pad, ACTION_POINTER_UP, 3,1400,800, 7,200,920);
        s = input.takeTouch();
        check(s[4] == -32767 && s[5] == 0, "release only camera");
        send(pad, ACTION_POINTER_DOWN | (1 << ACTION_POINTER_INDEX_SHIFT), 7,200,920, 3,130,130);
        check((input.takeTouch()[0] & 0x100) != 0, "jump");
        send(pad, ACTION_POINTER_UP | (1 << ACTION_POINTER_INDEX_SHIFT), 7,200,920, 3,130,130);
        check(input.takeTouch()[4] == -32767, "run while jumping");
        send(pad, ACTION_CANCEL, 7,200,920);
        check(java.util.Arrays.equals(input.takeTouch(), new int[7]), "cancel");
        send(pad, ACTION_DOWN, 4,200,800);
        send(pad, ACTION_MOVE, 4,200,600);
        send(pad, ACTION_DOWN, 8,200,800);
        check(input.takeTouch()[4] == 0, "fresh gesture after lost up");
        send(pad, ACTION_MOVE, 8,200,600);
        check(input.takeTouch()[4] == 32767, "new owner");
        send(pad, ACTION_UP, 8,200,600);
        check(java.util.Arrays.equals(input.takeTouch(), new int[7]), "final up");

        android.content.SharedPreferences prefs = context.getSharedPreferences("controls-test", 0);
        prefs.edit().clear().putBoolean("swipe", true).apply();
        int[] delta = new int[2];
        pad = new TouchPad(context, input);
        pad.enableTurn(degrees -> {});
        pad.configure(prefs, (x, y) -> { delta[0] += x; delta[1] += y; });
        pad.layout(0, 0, 2000, 1080);
        send(pad, ACTION_DOWN, 3,200,800);
        send(pad, ACTION_MOVE, 3,200,600);
        send(pad, ACTION_POINTER_DOWN | (1 << ACTION_POINTER_INDEX_SHIFT), 3,200,600, 4,1500,800);
        send(pad, ACTION_MOVE, 4,1540,790, 3,200,600);
        int[] moved = input.takeTouch();
        check(moved[4] == 32767 && moved[5] == 0 && moved[6] == 0, "swipe while running");
        check(delta[0] == 40 && delta[1] == -10, "relative camera");
        send(pad, ACTION_CANCEL, 3,200,600, 4,1540,790);
        check(java.util.Arrays.equals(input.takeTouch(), new int[7]), "cancel swipe");
        pad.editLayout(size -> {});
        send(pad, ACTION_DOWN, 1,140,140);
        send(pad, ACTION_MOVE, 1,500,500);
        send(pad, ACTION_UP, 1,500,500);
        pad.resizeSelected(130);
        pad.saveLayout(prefs);
        check(prefs.getInt("size.0", 0) == 130 && prefs.getFloat("cx.0", 0) > .2f, "save layout");
        pad.resetLayout();
        pad.saveLayout(prefs);
        check(prefs.getInt("size.0", 0) == 100 && prefs.getFloat("cx.0", 0) < 0, "reset layout");
        prefs.edit().clear().apply();
    }
}
