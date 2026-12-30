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
| `getFeatureList` | All 45 required core flags in [dxvk_required.inc](../../android/native/dxvk_required.inc), including core robustBufferAccess, depthClamp, geometry shaders, dual-source blending and descriptor indexing |
| Required extensions | Swapchain. Without the mobile patch, also require BC compression, EXT depth clip enable with depthClipEnable and EXT robustness2 with robustBufferAccess2 and nullDescriptor. |
| Maintenance compatibility patch | Query extension features by name as DXVK does at API 1.3. Missing maintenance5/6 requires the compatibility export. |
| `checkDeviceCompatibility`, `dxvk_limits.h` | 128 bytes with the mobile patch. For older builds require 256 bytes or defer to DXVK when descriptor heaps may be available. |

### Experimental D3D9 mobile paths in 0.3.6

The final patch exports `dxvk_android_mobile_compat` version 1. The probe checks the actual packaged library before relaxing a requirement. Look for `DXVK mobile path` in logcat to see which paths were requested.

- If BC support is missing, texture uploads decode DXT1–5 and ATI1/2 (BC1–5 UNORM) to RGBA8 on the CPU. Source pitches and sRGB views are preserved. Decoded GPU textures take about 4–8 times the original compressed space. GPU readback into a compressed allocation is rejected. Compile [test_bc.cpp](test_bc.cpp) with the patched `src/d3d9` on the include path to test the decoder.
- Below 256 bytes, DXVK disables independent graphics pipeline libraries and descriptor heaps/buffers and packs active push ranges. A layout larger than the driver limit fails explicitly. There is no spill buffer. First-use pipeline compilation can take longer.
- With core depth clamping, clipping and clamping cannot be selected independently. Check near-plane and far-plane geometry.
- Without robustBufferAccess2, DXVK uses core robustBufferAccess. Missing nullDescriptor selects ordinary descriptor sets and substitute resources for unbound D3D9 slots, presentation and internal passes. Core robustness and dummy resources cannot guarantee identical out-of-range reads or discarded writes. Check textures, depth, HUD and a second launch.

### Reproducing #5

Build with the updated probe, select the system driver and keep the original settings for the first run. After an error or crash, use the launcher's log export. In `logcat.txt`, find the `me_pc` entries for the matching launch.

- A preflight failure lists the GPU and missing requirements. Keep the entire list, driver version and API version.
- If `DXVK preflight passed` appears, check the first subsequent DXVK error and native crash backtrace. The probe does not create a logical device, a real swapchain or shader pipelines.
- If the service exits during probing, include the crash record for the `:vulkan` process. Remove private information before sharing logs.

[The native regression test](../../android/tests/VulkanProbeTest.c) injects synthetic device queries. It exercises each flag separately, missing extensions, split queues, push constant limits, combined failures and both maintenance paths. Run it again after changing the requirements.
