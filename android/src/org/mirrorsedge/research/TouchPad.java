package org.mirrorsedge.research;

import android.content.Context;
import android.graphics.*;
import android.util.SparseArray;
import android.view.MotionEvent;
import android.view.View;

/**
 * On-screen controller for playing without a gamepad (mockup runner_apk_touch_controls_v2,
 * adjusted with the user): large LB/LT at the left thumb, RB/RT at the right, A/B/X/Y on
 * the right above the thumb area, small BACK/START at the top. Both sticks float: a finger
 * on the free left half becomes the run stick and on the free right half the camera stick,
 * centred where the finger landed; released, they return (dimmed) to their rest places.
 * Multi-touch: every pointer owns one control until it lifts. Layout units are the
 * mockup's 640x400 frame, scaled by the view height and anchored left/right.
 */
final class TouchPad extends View {
    private static final int LT = -3, RT = -4;  // triggers (analog axes, sent fully pressed)
    private static final int TURN_LEFT = -5, TURN_RIGHT = -6;  // quick turns (PC version only)

    /** A button: rectangle or circle in mockup units, the guest bit (or trigger id) and labels. */
    private static final class Key {
        final float left, top, w, h; final boolean fromRight, fromBottom, round, accent, centred;
        final int bit; final String label, hint;
        boolean down;
        final RectF rect = new RectF();
        Key(float left, float top, float w, float h, boolean fromRight, boolean fromBottom, boolean round, boolean accent, boolean centred, int bit, String label, String hint) {
            this.left = left; this.top = top; this.w = w; this.h = h; this.fromRight = fromRight; this.fromBottom = fromBottom;
            this.round = round; this.accent = accent; this.centred = centred; this.bit = bit; this.label = label; this.hint = hint;
        }
    }

    /** A floating stick: rest place, current base and knob. */
    private static final class Stick {
        final boolean right; final String label;
        float restX, restY, radius, baseX, baseY, knobX, knobY;
        int pointer = -1;
        Stick(boolean right, String label) { this.right = right; this.label = label; }
        boolean held() { return pointer >= 0; }
        void rest() { pointer = -1; baseX = knobX = restX; baseY = knobY = restY; }
    }

    // Limit only the visual feedback. Every pointer sample still reaches the game.
    private int dragIntervalMs;
    private long lastDraw;
    private boolean pendingDrag;
    private final Runnable redrawDrag = () -> { pendingDrag = false; invalidate(); };
    void setDragInterval(int ms) { dragIntervalMs = ms; }

    private final GuestInput input;
    private Key[] keys = {
        new Key(22, 44, 118, 52, false, false, false, true, false, 0x100, "LB", Tr.t("вверх · прыжок")),
        new Key(150, 44, 96, 52, false, false, false, false, false, LT, "LT", Tr.t("вниз · подкат")),
        new Key(22, 44, 96, 52, true, false, false, false, false, 0x200, "RB", Tr.t("разворот")),
        new Key(128, 44, 96, 52, true, false, false, false, false, RT, "RT", Tr.t("атака")),
        // A/B/X/Y above the camera stick, leaving the lower right free for it (user request).
        new Key(64, 284, 40, 40, true, true, true, false, false, 0x8000, "Y", null),
        new Key(18, 242, 40, 40, true, true, true, false, false, 0x2000, "B", null),
        new Key(110, 242, 40, 40, true, true, true, false, false, 0x4000, "X", null),
        new Key(64, 200, 40, 40, true, true, true, false, false, 0x1000, "A", null),
        new Key(-60, 8, 52, 22, false, false, false, false, true, 0x20, "BACK", null),   // left = offset from the centre
        new Key(8, 8, 52, 22, false, false, false, false, true, 0x10, "START", null),
    };
    private final Stick run = new Stick(false, Tr.t("Бег")), look = new Stick(true, Tr.t("Обзор"));
    private final SparseArray<Key> owners = new SparseArray<>();  // pointer id -> button
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), stroke = new Paint(Paint.ANTI_ALIAS_FLAG), text = new Paint(Paint.ANTI_ALIAS_FLAG);
    private float scale = 1, density;
    private ControlMath.Motion swipe;
    private final ControlMath.Swipe finger = new ControlMath.Swipe();
    private int dead = 30, gain = 100;
    private PadLayout layout;
    private int selected = -1, dragging = -1;
    private float grabX, grabY;
    private java.util.function.IntConsumer editor;

    void configure(android.content.SharedPreferences prefs, ControlMath.Motion motion) {
        dead = prefs.getInt("touchDead", 5);
        gain = prefs.getInt("gain", 100);
        swipe = prefs.getBoolean("swipe", false) ? motion : null;
        layout = new PadLayout(keys.length + 2, prefs);
    }

    void editLayout(java.util.function.IntConsumer change) {
        editor = change;
        select(0);
    }
    void saveLayout(android.content.SharedPreferences prefs) { layout.save(prefs); }
    void resetLayout() {
        layout.reset();
        select(0);
        refreshLayout();
    }
    void resizeSelected(int percent) {
        layout.size[selected] = percent;
        refreshLayout();
    }
    private void select(int item) {
        selected = item;
        editor.accept(layout.size[item]);
    }
    private void refreshLayout() {
        if (getWidth() > 0 && getHeight() > 0) position(getWidth(), getHeight());
        invalidate();
    }
    private boolean editTouch(MotionEvent e) {
        int i = e.getActionIndex();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                float x = e.getX(), y = e.getY();
                int item = -1;
                for (int k = keys.length - 1; k >= 0; --k)
                    if (keys[k].rect.contains(x, y)) { item = k; break; }
                if (item < 0 && Math.hypot(x - run.restX, y - run.restY) <= run.radius) item = keys.length;
                if (item < 0 && Math.hypot(x - look.restX, y - look.restY) <= look.radius) item = keys.length + 1;
                if (item < 0) return true;
                select(item);
                dragging = e.getPointerId(0);
                grabX = x - layout.bounds[item].centerX();
                grabY = y - layout.bounds[item].centerY();
                invalidate();
                break;
            case MotionEvent.ACTION_MOVE:
                int at = e.findPointerIndex(dragging);
                if (at >= 0) {
                    layout.move(selected, e.getX(at) - grabX, e.getY(at) - grabY, getWidth(), getHeight());
                    refreshLayout();
                }
                break;
            case MotionEvent.ACTION_POINTER_UP:
                if (dragging == e.getPointerId(i)) dragging = -1;
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                dragging = -1;
                break;
        }
        return true;
    }
    private java.util.function.IntConsumer turn;

    /** Adds the buttons of the quick turn under LB/LT; the consumer gets the degrees. */
    void enableTurn(java.util.function.IntConsumer turn) {
        this.turn = turn;
        Key[] all = java.util.Arrays.copyOf(keys, keys.length + 2);
        all[keys.length] = new Key(22, 102, 118, 30, false, false, false, false, false, TURN_LEFT, "\u2190 90\u00B0", null);
        all[keys.length + 1] = new Key(150, 102, 96, 30, false, false, false, false, false, TURN_RIGHT, "90\u00B0 \u2192", null);
        keys = all;
    }

    TouchPad(Context context, GuestInput input) {
        super(context);
        this.input = input;
        density = context.getResources().getDisplayMetrics().density;
        stroke.setStyle(Paint.Style.STROKE);
        text.setColor(Color.WHITE);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        setClickable(true);
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        position(w, h);
    }

    private void position(int w, int h) {
        // Mockup proportions at 80 %: the mockup frame is a phone-sized preview; on a
        // tablet the full size covers too much of the picture.
        scale = h / 400f * 0.8f;
        for (Key k : keys) {
            float x = k.fromRight ? w - (k.left + k.w) * scale : k.centred ? w / 2f + k.left * scale : k.left * scale;
            float y = k.fromBottom ? h - (k.top + k.h) * scale : k.top * scale;
            k.rect.set(x, y, x + k.w * scale, y + k.h * scale);
        }
        run.radius = look.radius = 50 * scale;
        run.restX = (30 + 50) * scale;
        run.restY = h - (26 + 50) * scale;
        look.restX = w - (24 + 50) * scale;  // close to the right edge
        look.restY = h - (26 + 50) * scale;
        if (layout != null) {
            for (int i = 0; i < keys.length; ++i) {
                RectF r = keys[i].rect;
                r.set(layout.place(i, r.centerX(), r.centerY(), r.width(), r.height(), w, h));
            }
            placeStick(run, keys.length, w, h);
            placeStick(look, keys.length + 1, w, h);
        }
        // Layout can change mid-gesture (e.g. transient system bars). The
        // finger still owns its stick until Android ends that pointer.
        if (!run.held()) run.rest();
        if (!look.held()) look.rest();
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            // Reserve only the thumb zones, leaving Back available above them.
            int top = Math.max(0, h - Math.round(Math.min(h * 0.32f, 200 * density)));
            int edge = Math.round(32 * density);
            setSystemGestureExclusionRects(java.util.Arrays.asList(
                new Rect(0, top, edge, h), new Rect(w - edge, top, w, h)));
        }
        stroke.setStrokeWidth(Math.max(2, 1.2f * scale));
    }

    private void placeStick(Stick s, int i, int w, int h) {
        RectF r = layout.place(i, s.restX, s.restY, 2 * s.radius, 2 * s.radius, w, h);
        s.restX = r.centerX(); s.restY = r.centerY(); s.radius = r.width() / 2;
    }

    private boolean hasContacts() {
        return run.held() || look.held() || owners.size() != 0;
    }

    /** Lifts everything (menu opened, controller hidden). */
    void release() {
        owners.clear();
        for (Key k : keys) if (k.down) press(k, false);
        run.rest();
        look.rest();
        input.clear();
        invalidate();
    }

    private void press(Key k, boolean down) {
        k.down = down;
        if (k.bit == TURN_LEFT || k.bit == TURN_RIGHT) { if (down) turn.accept(k.bit == TURN_LEFT ? -90 : 90); }
        else if (k.bit == LT || k.bit == RT) input.touchTrigger(k.bit == LT, down);
        else input.button(k.bit, down, true);
    }

    private Key hit(float x, float y) {
        float slop = 6 * density;
        for (Key k : keys) if (x >= k.rect.left - slop && x <= k.rect.right + slop && y >= k.rect.top - slop && y <= k.rect.bottom + slop) return k;
        return null;
    }

    private void send(Stick s) {
        float dx = (s.knobX - s.baseX) / s.radius, dy = (s.knobY - s.baseY) / s.radius;
        int sensitivity = s.right ? gain : 100;
        dx = ControlMath.axis(dx, dead, sensitivity);
        dy = ControlMath.axis(dy, dead, sensitivity);
        if (s.right) input.touchRightStick(dx, dy); else input.touchStick(dx, dy);
    }

    private void grab(Stick s, int pointer, float x, float y) {
        s.pointer = pointer;
        if (s.right && swipe != null) {
            finger.begin(x, y);
            return;
        }
        // The base comes under the finger, kept fully on screen.
        s.baseX = Math.min(getWidth() - s.radius, Math.max(s.radius, x));
        s.baseY = Math.min(getHeight() - s.radius, Math.max(s.radius, y));
        drag(s, x, y);
    }

    private boolean drag(Stick s, float x, float y) {
        if (s.right && swipe != null) {
            finger.move(x, y, gain * 10.8f / Math.max(1, getHeight()), swipe);
            return false;
        }
        float oldX = s.knobX, oldY = s.knobY;
        float dx = x - s.baseX, dy = y - s.baseY, d = (float) Math.hypot(dx, dy);
        if (d > s.radius) { dx *= s.radius / d; dy *= s.radius / d; }
        s.knobX = s.baseX + dx; s.knobY = s.baseY + dy;
        send(s);
        return Math.round(oldX) != Math.round(s.knobX) || Math.round(oldY) != Math.round(s.knobY);
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (editor != null) return editTouch(e);
        int action = e.getActionMasked();
        switch (action) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN: {
                // Android may start a new stream without delivering the previous UP.
                if (action == MotionEvent.ACTION_DOWN && hasContacts()) release();
                int i = e.getActionIndex(), id = e.getPointerId(i);
                float x = e.getX(i), y = e.getY(i);
                Key k = hit(x, y);
                Stick s = x < getWidth() / 2f ? run : look;
                if (k != null) { owners.put(id, k); press(k, true); }
                else if (!s.held()) grab(s, id, x, y);
                invalidate();
                return true;
            }
            case MotionEvent.ACTION_MOVE:
                boolean moved = false;
                for (int i = 0; i < e.getPointerCount(); ++i) {
                    int id = e.getPointerId(i);
                    if (run.pointer == id) moved |= drag(run, e.getX(i), e.getY(i));
                    else if (look.pointer == id) moved |= drag(look, e.getX(i), e.getY(i));
                }
                if (moved && !pendingDrag) {
                    long delay = lastDraw + dragIntervalMs - android.os.SystemClock.uptimeMillis();
                    if (delay <= 0) invalidate();
                    else { pendingDrag = true; postDelayed(redrawDrag, delay); }
                }
                return true;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP: {
                int id = e.getPointerId(e.getActionIndex());
                Key k = owners.get(id);
                owners.remove(id);
                if (k != null && owners.indexOfValue(k) < 0) press(k, false);
                if (run.pointer == id) { run.rest(); input.touchStick(0, 0); }
                if (look.pointer == id) { look.rest(); input.touchRightStick(0, 0); }
                if (action == MotionEvent.ACTION_UP && hasContacts()) release();
                invalidate();
                return true;
            }
            case MotionEvent.ACTION_CANCEL:
                release();
                return true;
        }
        return super.onTouchEvent(e);
    }

    private void drawStick(Canvas c, Stick s) {
        boolean held = s.held();
        fill.setColor(held ? 0x38141414 : 0x1F141414);
        stroke.setColor(held ? 0xE6FFFFFF : 0x80FFFFFF);
        c.drawCircle(s.baseX, s.baseY, s.radius, fill);
        c.drawCircle(s.baseX, s.baseY, s.radius, stroke);
        fill.setColor(held ? 0xFFE24B4A : 0x99FFFFFF);
        c.drawCircle(s.knobX, s.knobY, 0.36f * s.radius, fill);
        if (!held) {
            text.setTextSize(11 * scale);
            text.setAlpha(200);
            c.drawText(s.label, s.restX, s.restY - s.radius - 8 * scale, text);
            text.setAlpha(255);
        }
    }

    @Override protected void onDraw(Canvas c) {
        lastDraw = android.os.SystemClock.uptimeMillis();
        if (pendingDrag) { removeCallbacks(redrawDrag); pendingDrag = false; }
        drawStick(c, run);
        if (swipe == null) drawStick(c, look);
        stroke.setColor(0xE6FFFFFF);
        for (Key k : keys) {
            int base = k.accent ? 0xD1E24B4A : 0x47141414;
            fill.setColor(k.down ? 0xF2E24B4A : base);
            if (k.round) {
                c.drawCircle(k.rect.centerX(), k.rect.centerY(), k.rect.width() / 2, fill);
                c.drawCircle(k.rect.centerX(), k.rect.centerY(), k.rect.width() / 2, stroke);
            } else {
                c.drawRect(k.rect, fill);
                c.drawRect(k.rect, stroke);
            }
            float unit = k.rect.width() / k.w;
            if (k.hint != null) {
                text.setTextSize(14 * unit);
                c.drawText(k.label, k.rect.centerX(), k.rect.centerY() - 2 * unit, text);
                text.setTextSize(10 * unit);
                c.drawText(k.hint, k.rect.centerX(), k.rect.centerY() + 12 * unit, text);
            } else {
                text.setTextSize((k.round ? 14 : 10) * unit);
                c.drawText(k.label, k.rect.centerX(), k.rect.centerY() + (k.round ? 5 : 3.5f) * unit, text);
            }
        }
        if (editor != null) {
            stroke.setColor(0xffff5656);
            c.drawRect(layout.bounds[selected], stroke);
        }
    }
}
