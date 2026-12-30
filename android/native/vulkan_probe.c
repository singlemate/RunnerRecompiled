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
static int has_maintenance_compat(void)
{
    void *lib = dlopen("libdxvk_d3d9.so", RTLD_NOW | RTLD_LOCAL);
    if (!lib) return 0;
    int (*version)(void) = (int (*)(void))dlsym(lib, "dxvk_android_maintenance_compat");
    int supported = version && version() == 1;
    dlclose(lib);
    return supported;
}

static int check_device(VkPhysicalDevice device, uint32_t api, PFN_vkGetPhysicalDeviceProperties properties,
                        PFN_vkEnumerateDeviceExtensionProperties extensions, PFN_vkGetPhysicalDeviceFeatures2 features,
                        char *error, size_t capacity)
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
    int core = api >= VK_API_VERSION_1_4 && p.apiVersion >= VK_API_VERSION_1_4;
    int swap = has_extension(list, n, VK_KHR_SWAPCHAIN_EXTENSION_NAME);
    int m5 = core || has_extension(list, n, VK_KHR_MAINTENANCE_5_EXTENSION_NAME);
    int m6 = core || has_extension(list, n, VK_KHR_MAINTENANCE_6_EXTENSION_NAME);
    free(list);
    VkPhysicalDeviceFeatures2 f = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2 };
    VkPhysicalDeviceMaintenance5Features five = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_5_FEATURES };
    VkPhysicalDeviceMaintenance6Features six = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_6_FEATURES };
    if (m5) f.pNext = &five;
    if (m6) { six.pNext = f.pNext; f.pNext = &six; }
    features(device, &f);
    if (swap && five.maintenance5 && six.maintenance6) return 1;
    if (swap && has_maintenance_compat()) {
        LOG("DXVK compatibility path: maintenance5=%u maintenance6=%u",
            five.maintenance5, six.maintenance6);
        return 1;
    }
    snprintf(error, capacity, "%s:%s%s%s", p.deviceName, swap ? "" : " VK_KHR_swapchain",
             five.maintenance5 ? "" : " VK_KHR_maintenance5", six.maintenance6 ? "" : " VK_KHR_maintenance6");
    return 0;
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
    if (api > VK_API_VERSION_1_4) api = VK_API_VERSION_1_4;
    const char *wsi[] = { "VK_KHR_surface", "VK_KHR_android_surface" };
    VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = api };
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
#undef PROC
    int supported = 0;
    uint32_t count = 0;
    snprintf(error, capacity, "vkEnumeratePhysicalDevices: 0");
    if (enumerate && properties && extensions && features &&
        enumerate(instance, &count, NULL) == VK_SUCCESS && count) {
        VkPhysicalDevice *devices = calloc(count, sizeof *devices);
        if (devices && enumerate(instance, &count, devices) == VK_SUCCESS) {
            for (uint32_t i = 0; i < count; ++i) {
                if (check_device(devices[i], api, properties, extensions, features, error, capacity)) {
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
    void *lib = load_driver();
    PFN_vkGetInstanceProcAddr get = lib ? (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr") : NULL;
    char error[512] = "libvulkan.so: vkGetInstanceProcAddr";
    if (get && probe(get, error, sizeof error)) return NULL;
    /* Driver names are UTF-8, whereas NewStringUTF requires modified UTF-8. */
    for (char *p = error; *p; ++p) if ((unsigned char)*p > 127) *p = '?';
    return (*env)->NewStringUTF(env, error);
}
