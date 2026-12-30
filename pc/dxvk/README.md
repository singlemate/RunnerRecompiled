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
meson setup build-android --cross-file android-arm64.cross.txt --buildtype=release \
  -Denable_dxgi=false -Denable_d3d8=false -Denable_d3d10=false -Denable_d3d11=false \
  -Dnative_sdl2=disabled -Dnative_sdl3=disabled -Dnative_glfw=disabled
ninja -C build-android
```

The result is `build-android/src/d3d9/libdxvk_d3d9.so` (~11.6 MB). It depends only on libandroid, libm, libdl and libc, plus the system Vulkan loader, which is loaded at run time. The runtime's Android host (`pc/runtime/rt_host_android.c`) loads it with `dlopen`, passes the view to it, and calls `Direct3DCreate9`.
