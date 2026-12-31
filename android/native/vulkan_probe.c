/* Runs in the private :vulkan process before game startup. No Vulkan link dependency. */
#include <android/log.h>
#include <dlfcn.h>
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>

#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "me_pc", __VA_ARGS__)

/* Same AdrenoTools arguments as pc/dxvk/dxvk-3.1.1-adreno750-loadop.patch. */
static void *load_driver(void)
{
    const char *dir = getenv("ME_GPU_DRIVER_DIR"), *name = getenv("ME_GPU_DRIVER_LIB");
    if (!dir && !name) return dlopen("libvulkan.so", RTLD_NOW);
    const char *libs = getenv("ME_NATIVE_LIB_DIR");
    if (!dir || !name || !libs) return NULL;
    char hooks[1024];
    if (snprintf(hooks, sizeof hooks, "%s/", libs) >= (int)sizeof hooks) return NULL;
    void *tools = dlopen("libadrenotools.so", RTLD_NOW);
    typedef void *(*Open)(int, int, const char *, const char *, const char *, const char *, const char *, void **);
    Open open_driver = tools ? (Open)dlsym(tools, "adrenotools_open_libvulkan") : NULL;
    return open_driver ? open_driver(RTLD_NOW, 1, NULL, hooks, dir, name, NULL, NULL) : NULL;
}

static int has_extension(const VkExtensionProperties *list, uint32_t count, const char *name)
{
    for (uint32_t i = 0; i < count; ++i)
        if (!strcmp(list[i].extensionName, name)) return 1;
    return 0;
}

/* A custom build may still ship the original DXVK. Only relax the
 * requirements when the packaged library advertises the fallback. */
enum { MAINTENANCE_COMPAT = 1, MOBILE_COMPAT = 2, LIMITED_D3D9 = 4 };
static int dxvk_compatibility(void)
{
    void *lib = dlopen("libdxvk_d3d9.so", RTLD_NOW | RTLD_LOCAL);
    if (!lib) return 0;
    int (*version)(void) = (int (*)(void))dlsym(lib, "dxvk_android_maintenance_compat");
    int supported = version && version() == 1 ? MAINTENANCE_COMPAT : 0;
    version = (int (*)(void))dlsym(lib, "dxvk_android_mobile_compat");
    if (version && version() == 1) supported |= MOBILE_COMPAT;
    version = (int (*)(void))dlsym(lib, "dxvk_android_d3d9_limited_features");
    if (version && version() == 1) supported |= LIMITED_D3D9;
    dlclose(lib);
    return supported;
}

/* DXVK enableQueues requires both capabilities in the same family. */
static int graphics_queue(VkPhysicalDevice device, PFN_vkGetPhysicalDeviceQueueFamilyProperties queues)
{
    uint32_t count = 0;
    queues(device, &count, NULL);
    if (!count) return 0;
    VkQueueFamilyProperties *families = calloc(count, sizeof *families);
    if (!families) return -1;
    queues(device, &count, families);
    const VkQueueFlags required = VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT;
    int found = 0;
    for (uint32_t i = 0; i < count; ++i) {
        if (families[i].queueCount && (families[i].queueFlags & required) == required) {
            found = 1;
            break;
        }
    }
    free(families);
    return found;
}

static void missing(char *error, size_t capacity, const char *name)
{
    size_t used = strlen(error);
    if (used < capacity) snprintf(error + used, capacity - used, " %s", name);
}

// Read back on the same VulkanCheck worker that ran the probe.
static _Thread_local uint32_t framebuffer_samples;

static int check_device(VkPhysicalDevice device, PFN_vkGetPhysicalDeviceProperties properties,
                        PFN_vkEnumerateDeviceExtensionProperties extensions, PFN_vkGetPhysicalDeviceFeatures2 features,
                        PFN_vkGetPhysicalDeviceQueueFamilyProperties queues,
                        int (*compatibility)(void), char *error, size_t capacity)
{
    VkPhysicalDeviceProperties p;
    properties(device, &p);
    LOG("Vulkan: %s vendor=%#x driver=%#x API %u.%u.%u", p.deviceName, p.vendorID, p.driverVersion,
        VK_API_VERSION_MAJOR(p.apiVersion), VK_API_VERSION_MINOR(p.apiVersion), VK_API_VERSION_PATCH(p.apiVersion));
    if (p.apiVersion < VK_API_VERSION_1_3) {
        snprintf(error, capacity, "%s: Vulkan %u.%u < 1.3", p.deviceName,
                 VK_API_VERSION_MAJOR(p.apiVersion), VK_API_VERSION_MINOR(p.apiVersion));
        return 0;
    }
    uint32_t n = 0;
    if (extensions(device, NULL, &n, NULL) != VK_SUCCESS || !n) {
        snprintf(error, capacity, "%s: vkEnumerateDeviceExtensionProperties", p.deviceName);
        return 0;
    }
    VkExtensionProperties *list = calloc(n, sizeof *list);
    if (!list || extensions(device, NULL, &n, list) != VK_SUCCESS) {
        free(list);
        snprintf(error, capacity, "%s: vkEnumerateDeviceExtensionProperties", p.deviceName);
        return 0;
    }
    int swap = has_extension(list, n, VK_KHR_SWAPCHAIN_EXTENSION_NAME);
    int depth = has_extension(list, n, VK_EXT_DEPTH_CLIP_ENABLE_EXTENSION_NAME);
    int robust = has_extension(list, n, VK_EXT_ROBUSTNESS_2_EXTENSION_NAME);
    int heap = has_extension(list, n, "VK_EXT_descriptor_heap");
    /* DXVK requests API 1.3 and chains these features by extension name. */
    int m5 = has_extension(list, n, VK_KHR_MAINTENANCE_5_EXTENSION_NAME);
    int m6 = has_extension(list, n, VK_KHR_MAINTENANCE_6_EXTENSION_NAME);
    free(list);

    VkPhysicalDeviceVulkan13Features vk13 = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES };
    VkPhysicalDeviceVulkan12Features vk12 = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, .pNext = &vk13 };
    VkPhysicalDeviceVulkan11Features vk11 = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES, .pNext = &vk12 };
    VkPhysicalDeviceFeatures2 core = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &vk11 };
    VkPhysicalDeviceDepthClipEnableFeaturesEXT clip = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DEPTH_CLIP_ENABLE_FEATURES_EXT };
    VkPhysicalDeviceRobustness2FeaturesEXT robustness = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT };
    VkPhysicalDeviceMaintenance5FeaturesKHR five = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_5_FEATURES_KHR };
    VkPhysicalDeviceMaintenance6FeaturesKHR six = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_6_FEATURES_KHR };
    if (depth) { clip.pNext = core.pNext; core.pNext = &clip; }
    if (robust) { robustness.pNext = core.pNext; core.pNext = &robustness; }
    if (m5) { five.pNext = core.pNext; core.pNext = &five; }
    if (m6) { six.pNext = core.pNext; core.pNext = &six; }
    features(device, &core);

    int queue = graphics_queue(device, queues);
    int needs_mobile = !core.features.textureCompressionBC || !clip.depthClipEnable
        || !robustness.robustBufferAccess2 || !robustness.nullDescriptor || p.limits.maxPushConstantsSize < 256;
    int needs_maintenance = !five.maintenance5 || !six.maintenance6;
    int limited = 0;
#define DXVK_FEATURE(group, name) limited |= !group.name
#include "dxvk_limited.inc"
#undef DXVK_FEATURE
    int caps = needs_mobile || needs_maintenance || limited ? compatibility() : 0;
    int compat = needs_maintenance && (caps & MAINTENANCE_COMPAT);
    int mobile = needs_mobile && (caps & MOBILE_COMPAT);
    if (mobile) LOG("DXVK mobile path: decodeBC=%d compactPush=%d coreDepth=%d coreRobust=%d dummyBindings=%d",
        !core.features.textureCompressionBC, p.limits.maxPushConstantsSize < 256,
        !clip.depthClipEnable, !robustness.robustBufferAccess2, !robustness.nullDescriptor);
    LOG("DXVK: GPU=%s graphics+compute=%d pushConstants=%u BC=%u depthClip=%u "
        "robustBufferAccess2=%u nullDescriptor=%u maintenance5=%u maintenance6=%u compat=%d",
        p.deviceName, queue, p.limits.maxPushConstantsSize, core.features.textureCompressionBC,
        clip.depthClipEnable, robustness.robustBufferAccess2, robustness.nullDescriptor,
        five.maintenance5, six.maintenance6, compat);

    /* Mirror DxvkDeviceCapabilities::getFeatureList in patched DXVK 3.1.1.
     * Report all failures on this device so testers need only one log. */
    snprintf(error, capacity, "%s:", p.deviceName);
    int ok = 1;
#define REQUIRE(condition, name) do { if (!(condition)) { missing(error, capacity, name); ok = 0; } } while (0)
    REQUIRE(queue == 1, queue < 0 ? "queue allocation failed" : "graphics+compute queue");
    REQUIRE(swap, "VK_KHR_swapchain");
    if (!mobile) {
        REQUIRE(depth, "VK_EXT_depth_clip_enable");
        if (depth) REQUIRE(clip.depthClipEnable, "depthClipEnable");
        REQUIRE(robust, "VK_EXT_robustness2");
        if (robust) {
            REQUIRE(robustness.robustBufferAccess2, "robustBufferAccess2");
            REQUIRE(robustness.nullDescriptor, "nullDescriptor");
        }
        REQUIRE(core.features.textureCompressionBC, "textureCompressionBC");
    }
    if (compat) {
        LOG("DXVK compatibility path: maintenance5=%u maintenance6=%u",
            five.maintenance5, six.maintenance6);
    } else {
        REQUIRE(five.maintenance5, "VK_KHR_maintenance5");
        REQUIRE(six.maintenance6, "VK_KHR_maintenance6");
    }

    /* DXVK only waives the 256-byte limit with a descriptor heap enabled.
     * Its driver/config policy is internal. Defer ambiguous cases to DXVK. */
    if (mobile) {
        REQUIRE(p.limits.maxPushConstantsSize >= 128, "maxPushConstantsSize<128");
    } else if (p.limits.maxPushConstantsSize < 256) {
        if (heap && five.maintenance5 && six.maintenance6) {
            LOG("DXVK: push constant limit depends on descriptor heap selection");
        } else {
            char limit[64];
            snprintf(limit, sizeof limit, "maxPushConstantsSize=%u (<256)", p.limits.maxPushConstantsSize);
            REQUIRE(0, limit);
        }
    }
#define DXVK_FEATURE(group, name) REQUIRE(group.name, #name)
#include "dxvk_required.inc"
    if (!(caps & LIMITED_D3D9)) {
#include "dxvk_limited.inc"
    } else if (limited) {
        LOG("DXVK D3D9 limited features: nonSolid=%u multiDraw=%u multiViewport=%u clip=%u cull=%u",
            core.features.fillModeNonSolid, core.features.multiDrawIndirect, core.features.multiViewport,
            core.features.shaderClipDistance, core.features.shaderCullDistance);
    }
#undef DXVK_FEATURE
#undef REQUIRE
    if (ok) {
        framebuffer_samples = p.limits.framebufferColorSampleCounts
            & p.limits.framebufferDepthSampleCounts & p.limits.framebufferStencilSampleCounts;
        LOG("DXVK preflight passed: %s, framebuffer samples %#x", p.deviceName, framebuffer_samples);
    }
    return ok;
}

static int probe(PFN_vkGetInstanceProcAddr get, char *error, size_t capacity)
{
    PFN_vkEnumerateInstanceVersion version = (PFN_vkEnumerateInstanceVersion)get(NULL, "vkEnumerateInstanceVersion");
    PFN_vkCreateInstance create = (PFN_vkCreateInstance)get(NULL, "vkCreateInstance");
    uint32_t api = 0;
    if (!version || !create || version(&api) != VK_SUCCESS || api < VK_API_VERSION_1_3) {
        snprintf(error, capacity, "Vulkan loader < 1.3");
        return 0;
    }
    /* Match DxvkVulkanApiVersion even on a Vulkan 1.4 loader. */
    const char *wsi[] = { "VK_KHR_surface", "VK_KHR_android_surface" };
    VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_3 };
    VkInstanceCreateInfo info = { .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app,
        .enabledExtensionCount = 2, .ppEnabledExtensionNames = wsi };
    VkInstance instance;
    VkResult result = create(&info, NULL, &instance);
    if (result != VK_SUCCESS) {
        snprintf(error, capacity, "vkCreateInstance: %d", result);
        return 0;
    }
#define PROC(name) ((PFN_##name)get(instance, #name))
    PFN_vkDestroyInstance destroy = PROC(vkDestroyInstance);
    PFN_vkEnumeratePhysicalDevices enumerate = PROC(vkEnumeratePhysicalDevices);
    PFN_vkGetPhysicalDeviceProperties properties = PROC(vkGetPhysicalDeviceProperties);
    PFN_vkEnumerateDeviceExtensionProperties extensions = PROC(vkEnumerateDeviceExtensionProperties);
    PFN_vkGetPhysicalDeviceFeatures2 features = PROC(vkGetPhysicalDeviceFeatures2);
    PFN_vkGetPhysicalDeviceQueueFamilyProperties queues = PROC(vkGetPhysicalDeviceQueueFamilyProperties);
#undef PROC
    int supported = 0;
    uint32_t count = 0;
    if (!enumerate || !properties || !extensions || !features || !queues) {
        snprintf(error, capacity, "Vulkan: missing physical device query function");
    } else if ((result = enumerate(instance, &count, NULL)) != VK_SUCCESS || !count) {
        snprintf(error, capacity, "vkEnumeratePhysicalDevices: %d (count=%u)", result, count);
    } else {
        VkPhysicalDevice *devices = calloc(count, sizeof *devices);
        if (!devices) {
            snprintf(error, capacity, "Vulkan: device allocation failed");
        } else if ((result = enumerate(instance, &count, devices)) != VK_SUCCESS || !count) {
            snprintf(error, capacity, "vkEnumeratePhysicalDevices: %d (count=%u)", result, count);
        } else {
            for (uint32_t i = 0; i < count; ++i) {
                if (check_device(devices[i], properties, extensions, features, queues,
                                 dxvk_compatibility, error, capacity)) {
                    supported = 1;
                    break;
                }
                LOG("Vulkan: %s", error);
            }
        }
        free(devices);
    }
    if (destroy) destroy(instance, NULL);
    return supported;
}

JNIEXPORT jstring JNICALL Java_org_mirrorsedge_research_VulkanCheck_checkDriver(JNIEnv *env, jclass cls)
{
    (void)cls;
    framebuffer_samples = 0;
    void *lib = load_driver();
    PFN_vkGetInstanceProcAddr get = lib ? (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr") : NULL;
    char error[3072] = "libvulkan.so: vkGetInstanceProcAddr";
    if (get && probe(get, error, sizeof error)) return NULL;
    /* Driver names are UTF-8, whereas NewStringUTF requires modified UTF-8. */
    for (char *p = error; *p; ++p) if ((unsigned char)*p > 127) *p = '?';
    return (*env)->NewStringUTF(env, error);
}

JNIEXPORT jint JNICALL Java_org_mirrorsedge_research_VulkanCheck_framebufferSamples(JNIEnv *env, jclass cls)
{
    (void)env;
    (void)cls;
    return (jint)framebuffer_samples;
}
