# DXVK Native for Android (PC port)

The PC port's Direct3D 9 bridge (`pc/runtime/rt_d3d9*.c`) calls the host's D3D9 objects through their vtables by index. On Android ARM64 the host D3D9 is DXVK Native 3.1.1 with an Android window-system backend added by this project.

## Contents

- `dxvk-3.1.1-android.patch` changes the DXVK 3.1.1 sources (DXVK is under the zlib license; the patch and the new `src/wsi/android/wsi_platform_android.cpp` are offered under the same license):
  - a new WSI backend, `src/wsi/android/wsi_platform_android.cpp`. It has one monitor (the app's view) and creates its surface with `vkCreateAndroidSurfaceKHR` from the `ANativeWindow` handed over with `dxvk_android_set_window()`.
  - `meson.build`: on Android, no SDL or GLFW is needed (`-DDXVK_WSI_ANDROID`). `src/wsi/meson.build` adds the backend and links `libandroid`.
  - `src/d3d9/d3d9.sym`: `dxvk_android_set_window` is exported.
- `dxvk-3.1.1-maintenance-compat.patch` adds experimental Vulkan 1.3 paths for drivers missing maintenance5 or maintenance6. The Android probe accepts these drivers only if the packaged library exports `dxvk_android_maintenance_compat` version 1. Vulkan 1.3, swapchain support and other DXVK device requirements still apply.
  - Without maintenance5, DXVK creates temporary shader modules and images for layout queries, uses 32-bit pipeline flags and binds index buffers without a separate range limit.
  - Without maintenance6, DXVK uses core descriptor and push constant commands and skips indexed draws with no index buffer. Either fallback disables descriptor heaps and descriptor buffers.
  - Check logcat for `DXVK compatibility path` and both feature values. Test the menu, a level, suspend/resume and a second launch with the same driver.
- `android-arm64.cross.txt` is the meson cross file. Replace `@NDK_BIN@` with `<NDK>/toolchains/llvm/prebuilt/<host>/bin`.

## Build (Windows host, NDK r30, meson 1.9.1, ninja 1.12.1, glslang 16.5.0 on PATH)

```
cd dxvk-3.1.1                       # release tarball with submodules
patch -p1 < dxvk-3.1.1-android.patch  # sources with LF line ends, as in the release tarball
patch -p1 < dxvk-3.1.1-adreno750-loadop.patch  # optional load_store_op_none, custom driver through libadrenotools
patch -p1 < dxvk-3.1.1-maintenance-compat.patch
patch -p1 < dxvk-3.1.1-mobile.patch
patch -p1 < dxvk-3.1.1-g57.patch  # Android D3D9 only, includes dxbc-spirv SM3 sources
patch -p1 < dxvk-3.1.1-profile.patch  # Android only
patch -p1 < dxvk-3.1.1-warmup.patch  # Android only
patch -p1 < dxvk-3.1.1-prologue.patch  # Android only
patch -p1 < dxvk-3.1.1-draw.patch  # Android only
meson setup build-android --cross-file android-arm64.cross.txt --buildtype=release \
  -Denable_dxgi=false -Denable_d3d8=false -Denable_d3d10=false -Denable_d3d11=false \
  -Dnative_sdl2=disabled -Dnative_sdl3=disabled -Dnative_glfw=disabled
ninja -C build-android
```

The result is `build-android/src/d3d9/libdxvk_d3d9.so` (~11.6 MB). It depends only on libandroid, libm, libdl and libc, plus the system Vulkan loader, which is loaded at run time. The runtime's Android host (`pc/runtime/rt_host_android.c`) loads it with `dlopen`, passes the view to it, and calls `Direct3DCreate9`.

## Vulkan preflight and Mali investigation

[Issue #5](https://github.com/singlemate/RunnerRecompiled/issues/5) reports a black screen followed by a crash on an OPPO Find X9 Pro with the system driver on 0.3.3. There is no driver feature dump or crash log in the report. The symptom alone cannot identify the failing component.

The patched DXVK 3.1.1 source already selects tiled rendering hints for ARM proprietary and Mesa PanVK drivers in `DxvkDevice::getPerfHints`. The Android probe evaluates each GPU separately using the selected loader. It does not reject a GPU by name. When updating DXVK, compare these checks against the source **after applying all Android patches**.

| DXVK source | Android check |
| --- | --- |
| `dxvk_instance.h`, `DxvkVulkanApiVersion` | Vulkan 1.3 loader and physical device, instance with surface and Android surface support |
| `dxvk_device_info.cpp`, `enableQueues` | A nonempty family supporting graphics and compute together |
| `getFeatureList` | All 40 required core flags in [dxvk_required.inc](../../android/native/dxvk_required.inc), including core robustBufferAccess, depthClamp, geometry shaders, dual-source blending and descriptor indexing |
| Required extensions | Swapchain. Without the mobile patch, also require BC compression, EXT depth clip enable with depthClipEnable and EXT robustness2 with robustBufferAccess2 and nullDescriptor. |
| Maintenance compatibility patch | Query extension features by name as DXVK does at API 1.3. Missing maintenance5/6 requires the compatibility export. |
| `checkDeviceCompatibility`, `dxvk_limits.h` | 128 bytes with the mobile patch. For older builds require 256 bytes or defer to DXVK when descriptor heaps may be available. |

### Experimental D3D9 mobile paths in 0.3.6

The final patch exports `dxvk_android_mobile_compat` version 1. The probe checks the actual packaged library before relaxing a requirement. Look for `DXVK mobile path` in logcat to see which paths were requested.

- If BC support is missing, texture uploads decode DXT1–5 and ATI1/2 (BC1–5 UNORM) to RGBA8 on the CPU. Source pitches and sRGB views are preserved. Decoded GPU textures take about 4–8 times the original compressed space. GPU readback into a compressed allocation is rejected. Compile [test_bc.cpp](test_bc.cpp) with the patched `src/d3d9` on the include path to test the decoder.
- Below 256 bytes, DXVK disables independent graphics pipeline libraries and descriptor heaps/buffers and packs active push ranges. A layout larger than the driver limit fails explicitly. There is no spill buffer. First-use pipeline compilation can take longer.
- With core depth clamping, clipping and clamping cannot be selected independently. Check near-plane and far-plane geometry.
- Without robustBufferAccess2, DXVK uses core robustBufferAccess. Missing nullDescriptor selects ordinary descriptor sets and substitute resources for unbound D3D9 slots, presentation and internal passes. Core robustness and dummy resources cannot guarantee identical out-of-range reads or discarded writes. Check textures, depth, HUD and a second launch.

### Experimental Android D3D9 paths in 0.4.7

Build the probe and library together. Only a library exporting
`dxvk_android_d3d9_limited_features` version 1 may omit the five flags in
[dxvk_limited.inc](../../android/native/dxvk_limited.inc). Older mobile builds
still need all five. The capability is independent of the BC and maintenance
fallbacks. The patch targets the D3D9-only Android build above.

- Without fillModeNonSolid, D3D9 requests for wireframe or points use solid fill.
- Without multiDrawIndirect, split indexed and non-indexed indirect batches
  into ordered single draws at the original stride. SM3 has no DrawIndex.
- Without multiViewport, use one viewport and scissor. D3D9 already exposes one.
- Without shaderClipDistance, report zero user clip planes, omit their SM3
  declarations and stores, and use a fixed-function vertex shader compiled
  without ClipDistance. Normal view frustum clipping remains. Applications
  forcing additional planes may show artifacts, especially in reflections.
- D3D9 SM3 and the fixed-function shaders have no CullDistance output. Keep
  normal rasterizer face culling. Do not apply this assumption to D3D11.

On a device with support, use the normal path for each feature independently.
Verify the actual logs for both preflight and logical device creation. A passing
probe does not guarantee a rendered frame.

### Framebuffer samples and Mali-G57 regression

The launcher intersects the Vulkan color, depth and stencil sample count
masks. If the requested MSAA count is missing, use 1x for the game preset
and existing settings. A zero mask means unknown. Supported settings are
left alone. These limits cannot guarantee support for every image format.

On Redmi Note 14 Pro 4G (24116RACCG, Android 16, Mali-G57 MC2 54.1.0)
the intersection is 0xd (1x, 4x, 8x). With MaxMultisamples=2 the engine
requested a D24S8 surface and two color targets and got D3DERR_NOTAVAILABLE
before dereferencing a null surface at the title screen. To retest, start
with 2x in TdEngine.ini, check for the 1x fallback in logcat and confirm
that the animated title appears. Check pc-runtime.log for failing Create
calls. The presentation parameters alone describe the swapchain and can
show no MSAA even when the offscreen targets request 2x.

On this phone the 0.4.7 APK reached Training Area with the system driver,
1200x536, a 30 FPS cap, economy settings and enhanced PhysX off. Two short
SurfaceFlinger samples at the first prompt averaged 16.5 FPS. Three windows
including movement (6.5 to 8.6 seconds each) averaged 14.7, 19.2 and 17.3
FPS. These include pauses in movement, and are not a full chapter benchmark.
The engine still reported StretchRect D3DERR_INVALIDCALL at the title screen.
The first 64 failures consumed the diagnostic limit, so later failures
may not have been recorded. Check reflections and post-processing separately.

### Mali-G57 performance retest

The updated patch adds the 2/5 mode to Android WSI. Rebuild DXVK before
packaging. In the launcher, this mode is appended to preserve saved scale
indices. Android keeps both clusters available when the second cluster
has less than 75% of peak CPU capacity or capacity is unreadable. On the
Helio G100 the frequency ratio alone (2.0 vs 2.2 GHz) hid a capacity
difference of 348 vs 1024. The old affinity excluded both Cortex-A76 cores.

At 2/5 scale, if the second cluster has less than half the capacity of
the fastest one and at least two fast cores are available, the runtime
uses the fast cores for replacement UE3 rendering threads. The runtime waits until
CreateDevice succeeds to avoid pinning initialization work. DXVK starts
shader workers lazily, so they explicitly restore the allowed CPU set
of the app main thread.
Check the Renderer tid lines in pc-runtime.log and Cpus_allowed_list
for the individual threads. A different scale restores normal scheduling.

For BC1/3 uploads with whole blocks the decoder dispatches once per mip
and copies four 16-byte rows per block. Other formats and partial edges
use the clipped loop. On this Redmi, median CPU time per 1024x1024 image
in three batches of 24 decodes on CPU 7 dropped from 4.76 to 2.54 ms
for BC1 and 6.32 to 4.26 ms for BC3. This measures uploads, not frame rate.

For the frame test, use the system driver, 30 FPS cap, enhanced PhysX off,
no upscaler and the first jump prompt in Training Area. Sample the actual
presentation timestamps (second column of SurfaceFlinger --latency on
the game SurfaceView), deduplicating overlapping windows. Exclude loading
and the opening cinematic. At 1200x536 the original two short samples
averaged 16.5 FPS and the CPU scheduling change alone yielded 23.6 and
25.1 FPS. At 960x432 with the new decoder and the same effects enabled,
560 intervals over 19.65 seconds averaged 28.5 FPS.

With the final [Mali-G57 preset](../../android/builder/README.md), the
following short runs on this phone included the leading SurfaceFlinger
history and brief pauses between gestures. FPS ranges use full one-second
bins. These numbers include input overhead and do not predict other levels.

| Training Area sequence | Seconds | Mean FPS | FPS range | p95 frame time | Longest frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| First jump prompt | 22.74 | 28.54 | 28–29 | 42 ms | 84 ms |
| Three cycles of forward, camera right and left, backward | 32.18 | 23.50 | 15–29 | 67 ms | 218 ms |
| Three cycles of holding back and forward for 3 seconds each | 22.62 | 25.25 | 21–30 | 67 ms | 193 ms |

The 30 FPS cap is a target. Moving through the scene still dips below 25 FPS.
The Android thermal service reported status 0 at the end of the run.

### D3D9 frame test

Build [test_android_d3d9.cpp](test_android_d3d9.cpp) from the DXVK source
directory with the Android NDK and the native DirectX headers.

```sh
aarch64-linux-android29-clang++ -std=c++17 -static-libstdc++ -fno-emulated-tls \
  -Iinclude/native -Iinclude/native/windows -Iinclude/native/directx \
  -Iinclude/vulkan/include -DDXVK_WSI_ANDROID /path/to/test_android_d3d9.cpp \
  -o d3dtest -ldl -landroid -Wl,-z,max-page-size=16384
```

On Android, use a writable HOME for the test process and set DXVK_WSI_DRIVER
to Android. Pass the absolute path to the packaged libdxvk_d3d9.so as the
only argument. The test creates a 320x180 ImageReader surface and checks the
pixels of a red fixed-function triangle and a green Shader Model 3 triangle
on a blue background. Exit status 0 requires two successful readbacks and
presentations. It does not measure frame rate or exercise the whole game.

### Reproducing #5

Build with the updated probe, select the system driver and keep the original settings for the first run. After an error or crash, use the launcher's log export. In `logcat.txt`, find the `me_pc` entries for the matching launch.

- A preflight failure lists the GPU and missing requirements. Keep the entire list, driver version and API version.
- If `DXVK preflight passed` appears, check the first subsequent DXVK error and native crash backtrace. The probe does not create a logical device, a real swapchain or shader pipelines.
- If the service exits during probing, include the crash record for the `:vulkan` process. Remove private information before sharing logs.

[The native regression test](../../android/tests/VulkanProbeTest.c) injects synthetic device queries. It exercises each flag separately, missing extensions, split queues, push constant limits, combined failures and both maintenance paths. Run it again after changing the requirements.

### Galaxy A34 5G

On Samsung SM-A346E (Mali-G68 MC4), the system loader and the physical device reported different Vulkan versions. These are observations for the specific firmware builds below.

| Firmware | Android | Mali driver | Loader | GPU Vulkan | Observed result |
|---|---|---|---|---|---|
| A346EXXU8CXG8 | 14 | r32p1 | 1.3 | 1.1.177 | Launch check rejected the driver before rendering. |
| A346EXXSADYG1 | 15 | r49p1 | 1.3 | 1.3.278 | Driver queried only. |
| A346EXXUAEYI7 | 16 | r49p1 | 1.4 | 1.3.278 | Driver queried only. |
| A346EXXSEEZC7 | 16 | r49p1 | 1.4 | 1.3.278 | Launch check passed and gameplay tested. |

The last driver lacks all five features in [dxvk_limited.inc](../../android/native/dxvk_limited.inc). The Android D3D9 fallback handled this configuration. The Vulkan 1.3 requirement still applies.

We used an **experimental Runner GPU Test build** with the 0.5.3 launcher, a 0.5.0 game library and development DXVK optimizations. These measurements do not establish the performance of the published 0.5.2 or 0.5.3 packages.

We repeated forward and backward movement and camera turns on the Training Area rooftop over USB. SurfaceFlinger presentation timestamps exclude loading. The Mali-G57 preset was applied with SGSR, 2× anisotropic filtering, no MSAA, dynamic shadows, bloom or enhanced PhysX. The short runs used a warm cache in the order shown.

| Render size | Cap | Duration | Mean FPS | 99th percentile frame time | Frames over 100 ms |
|---|---|---|---|---|---|
| 936×432 (2/5) | 30 | 20 min | 29.87 | 41.88 ms | 0 |
| 1168×536 (1/2) | 62 | 3 min | 37.79 | 33.47 ms | 1 |
| 1560×720 (2/3) | 62 | 3 min | 33.08 | 33.54 ms | 0 |
| 936×432 (2/5) | 62 | 3 min | 39.63 | 33.43 ms | 0 |

The 20-minute run completed without a crash. Battery temperature rose from 28.4 to 30.5 °C and the skin sensor from 36.1 to 39.0 °C. On the next launch DXVK read 4,878,493 bytes of pipeline cache and loaded 423 pipeline states. Background workers created 420 pipelines. Combat and other chapters were outside this test.
## D3D9 and Vulkan profiling on Android

Enable **Settings → Controls → D3D9 and Vulkan profiling** before starting
the game. This also displays the HUD. Profiling defaults to off and adds
overhead. The ordinary FPS monitor does not turn it on. Export logs to get
the last profiled run as `graphics-profile.log` (CSV). Starting another
profiled run replaces it. Unprofiled runs leave the last capture intact.

Each row ends at a successful Present after at least one second. Use
`1000 * sum(frames) / sum(window_ms)` for FPS. Separate level loads and menus
from play. The first interval includes startup counters. The HUD reads
the latest sample on a worker and shows counts and waits per frame.

- `frame_ms` and `worst_ms` measure mean and longest gaps between Presents.
  `cpu_ms` sums process CPU time per frame across cores. `thread_ms` covers
  the presenting thread (-1 across thread changes). `present_ms` measures
  wall time per frame in PresentImage, including any waits inside it.
- `gpu_ms` sums top-to-bottom timestamp spans of completed graphics execution
  buffers per frame. Results arrive asynchronously, can overlap and omit
  transfer-only work. This is neither utilization nor exclusive frame time.
  Do not add CPU and GPU values. Ignore intervals with zero `gpu_samples`,
  negative time or any `gpu_missed` (unsupported, exhausted or unreadable
  timestamps). Reads do not request VK_QUERY_RESULT_WAIT_BIT.
- Counts are interval totals. `d3d_draws` counts primitive draw calls including
  indexed and UP variants. `vk_draws` counts DXVK draw commands. These can
  differ after batching or internal passes. State counts track changes to
  render states, samplers and textures. `vk_binds` tracks graphics pipeline
  binds. Submissions and barriers use DXVK counters.
- Shader and pipeline times sum elapsed milliseconds across workers for
  uncached D3D9 shader construction and Vulkan pipeline creation. They may
  overlap. Uploads count dirty bytes in the D3D9 buffer-to-texture path,
  not total memory traffic. Worker counters may cross interval boundaries.
- `gpu_waits` and `gpu_wait_ms` total explicit DXVK fence/resource waits only.
  Zero does not exclude other blocking. Used and allocated bytes are DXVK
  heap snapshots, not total device memory consumption.

## Android pipeline warmup

On drivers without graphics pipeline libraries, DXVK records successful
vertex/fragment pairs and their packed graphics state in the app-private
cache directory (`ME_PC_WARMUP`). On later launches, registration of the
second shader schedules the combination on DXVK's existing compiler workers.
This uses the actual shaders registered by the game and DXVK's normal
untrusted-state validation. The normal draw path remains available on misses.
No shaders from other installations are distributed. A new scene still pays
for first use. Drivers with GPL retain their native library path.

The record file holds up to 1024 combinations per driver. A mismatched
schema, stride, driver version, pipeline UUID or checksum discards the list.
Increment the record version whenever DXVK's packed state ABI changes,
including changes that preserve its size. Omit `ME_PC_WARMUP` to disable
replay independently of the Vulkan cache and DXVK shader IR cache.

The Vulkan cache is capped at 64 MiB. Check the Vulkan header, vendor,
device and pipeline UUID before passing data to the driver. A joinable
background writer checkpoints after 750 ms of quiet or roughly four seconds
of continuous compilation. It replaces files via temporary siblings and
skips unchanged Vulkan data. Android can kill the game before a checkpoint.
The DXVK log reports loaded bytes, queued jobs and pipeline instances
successfully created on workers. Worker creation does not guarantee that a
draw never waited. Compare Present gaps as well as cumulative compiler time.

## First launch of the prologue on Adreno 830

The optional prologue profile was measured on Lenovo TB322FC with the
system Vulkan driver 0.800.72, GOG 41238, and 2/3 resolution. It covers the
menu and first rooftop view only. It is not a portable Vulkan cache.

`android/assets/prologue-v1.idx` starts with a warmup v1 header (40 bytes)
and 435 DXVK pipeline descriptors (544 bytes each) captured from the test
scene. It ends with a little-endian count and 460 offset/length pairs into
the user's SM3 UPK. The index contains neither shader bytecode nor driver
binaries. The offsets were matched by comparing shader bytecode at module
creation against length-prefixed SM3 records in the installed game.

During import PrologueSeed reads those ranges, checks the SHA-256 of the
complete result and atomically writes it into private cache storage. A
first launch without a prior import step can prepare the same data. The
system-driver path uses it only when both the pipeline and warmup files
are absent. DXVK requires a matching driver version and pipeline UUID.
D3D9 registers the selected modules at device creation. Normal pipeline
workers handle the matching states. Other configurations retain normal
compilation. The work moves earlier in startup and may increase CPU load.
Do not use the index with a different packed state ABI. Refresh the
capture, offsets and expected digest together if the ABI changes.

For a local test, compile PrologueSeed.java and android/tests/PrologueSeedTest.java
together. Run org.mirrorsedge.research.PrologueSeedTest from the repository
root with the path to the GOG game directory containing TdGame. Without
game data the test only checks the index size and the missing-file path.

## Android draw and texture batching

The draw patch joins adjacent, single-instance D3D9 triangle lists only
inside an existing unchanged command block. Indexed ranges must have the
same vertex offset. It does not reorder geometry. Each newly created sample
view gets a serial, with a separate bit for sRGB. Device reset clears the
slot cache. A single CS command owns references to all changed views for
a draw, including explicit null bindings.

With profiling on, each DXVK log line starting with `Draw stats` lists
elapsed ms, frames, dirty view slots, redundant slots skipped, texture CS
commands emitted and draws joined. The CSV texture_binds column still
counts D3D9 state changes. A CS command may carry several textures.
On devices without direct multi-draw, vk_draws now counts each fallback
draw instead of one per batch. Recollect older baselines for comparison.
