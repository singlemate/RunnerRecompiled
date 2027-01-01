# Android 0.3.8 · Testing Shatter

This opt-in CPU path uses [prasys's ARM64 bridge](https://github.com/prasys/RunnerRecompiled/tree/87791d4e4f6b2da19d03ffab5692c03e58246b64/pc/shatter)
and [Arecsu's Shatter](https://github.com/Arecsu/shatter) with sse2neon.
[Port notes and licenses](pc/shatter/UPSTREAM.md) describe their contributions.
The Windows builder compiles the C++17 sources with the Android NDK and links libc++ statically.
The first build after upgrading refreshes the NDK subset. Reuse the same personal signing key for APK updates.

## Test procedure

1. Open the Android launcher settings and find PhysX. Enable enhanced effects. This controls
   SystemSettings / PhysXEnhanced in TdEngine.ini separately from the solver choice.
   On a new installation the game generates this file during the first launch and the launcher applies
   the selection on restart. Existing installations retain the game's setting until you change it.
2. Select PhysX and enable timing logs. Warm up a checkpoint with destructible glass and another
   with hanging fabric. Record a repeatable route and play it at least three times per configuration.
3. Restart the game between runs. Keep resolution, graphics driver, frame cap, battery and thermal
   conditions comparable. Repeat with Shatter using particles alone, cloth alone and both.
   Disabling both selects the original path. Rigid bodies and queries always use PhysX.
4. Try Auto first, then 1–4 threads. Auto uses half the reported CPU count minus one, clamped to
   1–3. This controls the solver pool including its caller. Other game and scheduling threads are separate.
   The startup line `shatter: native fluids=… cloth=… threads=…` shows the pool size in use (0 when
   both effects are on PhysX).
5. Check glass, smoke, moving cloth, tearing, collisions, level changes and returning to the menu.
   For a problem, include the checkpoint, settings, SoC, driver and runtime log. Switch back to
   PhysX and disable timing logs to remove all Shatter hooks.

## Reading the log

Look for `shatter:` in pc-runtime.log or the me_pc logcat tag. Confirm SDK and scene hooks
and active object counts before comparing performance. With timing logs on the PhysX path the
SDK line ends with "hooked for timings only". The bridge checks the lifted PhysX 2.8.0
vtables. Unexpected layouts and NxCreatePhysicsSDKWithID are logged and left on the original path.
A scene can use the original solver for unsupported objects.

With timing enabled, each 600 successful fetches or scene release emits mean, p95, p99 and
maximum milliseconds for simulate and fetchResults on the calling thread. Failed polls are
accumulated until success. Samples aggregate scenes. They include waits and exclude asynchronous
work outside these calls. Neither the fetch intervals nor these timings measure displayed FPS.
Use the same diagnostics for both modes. The original timing path intercepts scene lifecycle and
timing calls without installing effect handlers.

For development, PcGameActivity accepts space-separated overrides in the envAdd intent extra.
Use ME_PC_SHATTER=1, PXSHIM_FLUID=off, PXSHIM_CLOTH=0, PXSHIM_THREADS=1..4 and
ME_PC_SHATTER_STATS=1 as needed. ME_PC_PHYS=log enables UE3 component counts.
PXSHIM_FLUID and PXSHIM_CLOTH accept off or 0. PXSHIM_THREADS=0 or text that is not a number selects Auto.

The same bridge serves the macOS port. Its defaults differ by platform and live in
pc/shatter/shim/switches.h as build flags: SHATTER_DEFAULT_ON (ME_PC_SHATTER unset: 0 on Android,
1 elsewhere), SHATTER_AUTO_MAX_THREADS (3 on Android, 8 elsewhere) and SHATTER_MAX_THREADS (4 on
Android, 16 elsewhere). pc/tests/shatter_switches.cpp checks them: it needs C++17 with pc/shatter/shim
on the include path and no other sources. Add -D__ANDROID__ on a desktop compiler to check Android's values.
The standalone pc/tests/shatter_smoke.cpp links with the eight objects under solver/fluid and
solver/cloth. Use C++17 with pc/shatter on the include path. It checks deterministic positions for
2,048 particles using 1–4 threads and a pinned cloth under gravity. It does not exercise game hooks.
