/* Build with NDK clang --target=aarch64-linux-android29 VulkanProbeTest.c -llog -ldl
 * and run on Android. No GPU or game data required. Exit code = failed line. */
#include "../native/vulkan_probe.c"

static int compat, split, chain_error;
static unsigned limit, api, extensions_mask;
static const char *disabled;
static char error[3072];

static int compatibility(void) { return compat; }

static void properties(VkPhysicalDevice device, VkPhysicalDeviceProperties *p)
{
    *p = (VkPhysicalDeviceProperties){ .apiVersion = api, .deviceName = "Test GPU",
        .limits.maxPushConstantsSize = limit,
        .limits.framebufferColorSampleCounts = 15,
        .limits.framebufferDepthSampleCounts = 13,
        .limits.framebufferStencilSampleCounts = 13 };
}

static void queues(VkPhysicalDevice device, uint32_t *count, VkQueueFamilyProperties *q)
{
    *count = 2;
    if (!q) return;
    q[0].queueCount = q[1].queueCount = 1;
    q[0].queueFlags = split ? VK_QUEUE_GRAPHICS_BIT : VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT;
    q[1].queueFlags = VK_QUEUE_COMPUTE_BIT;
}

enum { SWAP = 1, CLIP = 2, ROBUST = 4, FIVE = 8, SIX = 16, HEAP = 32 };
static VkResult extensions(VkPhysicalDevice device, const char *layer, uint32_t *count,
                           VkExtensionProperties *list)
{
    const char *names[] = { "VK_KHR_swapchain", "VK_EXT_depth_clip_enable", "VK_EXT_robustness2",
        "VK_KHR_maintenance5", "VK_KHR_maintenance6", "VK_EXT_descriptor_heap" };
    *count = 0;
    for (unsigned i = 0; i < 6; ++i) {
        if (!(extensions_mask & (1u << i))) continue;
        if (list) strcpy(list[*count].extensionName, names[i]);
        ++*count;
    }
    return VK_SUCCESS;
}

static int enabled(const char *name) { return !disabled || strcmp(name, disabled) != 0; }

static void features(VkPhysicalDevice device, VkPhysicalDeviceFeatures2 *f)
{
    VkPhysicalDeviceFeatures2 core = *f;
    VkPhysicalDeviceVulkan11Features vk11 = {0};
    VkPhysicalDeviceVulkan12Features vk12 = {0};
    VkPhysicalDeviceVulkan13Features vk13 = {0};
#define DXVK_FEATURE(group, name) group.name = enabled(#name)
#include "../native/dxvk_required.inc"
#include "../native/dxvk_limited.inc"
#undef DXVK_FEATURE
    if (disabled && !strcmp(disabled, "G57")) {
#define DXVK_FEATURE(group, name) group.name = 0
#include "../native/dxvk_limited.inc"
#undef DXVK_FEATURE
        core.features.textureCompressionBC = 0;
    } else {
        core.features.textureCompressionBC = enabled("textureCompressionBC");
    }
    f->features = core.features;
    unsigned seen = 0;
    for (VkBaseOutStructure *p = f->pNext; p; p = p->pNext) {
#define COPY(type, value) do { value.sType = p->sType; value.pNext = p->pNext; *(type *)p = value; } while (0)
        switch (p->sType) {
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES:
            COPY(VkPhysicalDeviceVulkan11Features, vk11); break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES:
            COPY(VkPhysicalDeviceVulkan12Features, vk12); break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES:
            COPY(VkPhysicalDeviceVulkan13Features, vk13); break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT:
            seen |= ROBUST;
            ((VkPhysicalDeviceRobustness2FeaturesEXT *)p)->nullDescriptor = enabled("nullDescriptor");
            ((VkPhysicalDeviceRobustness2FeaturesEXT *)p)->robustBufferAccess2 = enabled("robustBufferAccess2");
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DEPTH_CLIP_ENABLE_FEATURES_EXT:
            seen |= CLIP;
            ((VkPhysicalDeviceDepthClipEnableFeaturesEXT *)p)->depthClipEnable = enabled("depthClipEnable");
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_5_FEATURES_KHR:
            seen |= FIVE;
            ((VkPhysicalDeviceMaintenance5FeaturesKHR *)p)->maintenance5 = enabled("maintenance5");
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_6_FEATURES_KHR:
            seen |= SIX;
            ((VkPhysicalDeviceMaintenance6FeaturesKHR *)p)->maintenance6 = enabled("maintenance6");
            break;
        default: chain_error = 1;
        }
#undef COPY
    }
    if (seen != (extensions_mask & (CLIP | ROBUST | FIVE | SIX))) chain_error = 1;
}

static int accepts(unsigned mask, const char *feature)
{
    disabled = feature;
    extensions_mask = mask;
    return check_device(NULL, properties, extensions, features, queues, compatibility, error, sizeof error);
}

#define CHECK(x) do { if (!(x)) return __LINE__; } while (0)
int main(void)
{
    api = VK_API_VERSION_1_3;
    limit = 256;
    const unsigned base = SWAP | CLIP | ROBUST, all = base | FIVE | SIX;
    for (compat = 0; compat <= 1; ++compat) {
        CHECK(accepts(all, NULL));
        CHECK(framebuffer_samples == 13);
        CHECK(accepts(base, NULL) == compat);
        CHECK(accepts(base | FIVE, NULL) == compat);
        CHECK(accepts(base | SIX, NULL) == compat);
        CHECK(accepts(all, "maintenance5") == compat);
        CHECK(accepts(all, "maintenance6") == compat);
    }
    compat = 1;
#define DXVK_FEATURE(group, name) CHECK(!accepts(all, #name) && strstr(error, #name))
#include "../native/dxvk_required.inc"
#include "../native/dxvk_limited.inc"
#undef DXVK_FEATURE
    CHECK(!accepts(base, "depthClipEnable") && strstr(error, "depthClipEnable"));
    CHECK(!accepts(base, "nullDescriptor") && strstr(error, "nullDescriptor"));
    CHECK(!accepts(base, "robustBufferAccess2") && strstr(error, "robustBufferAccess2"));
    CHECK(!accepts(all & ~SWAP, NULL) && strstr(error, "VK_KHR_swapchain"));
    split = 1;
    CHECK(!accepts(all, NULL) && strstr(error, "graphics+compute"));
    split = 0;
    limit = 128;
    CHECK(!accepts(SWAP, "textureCompressionBC"));
    CHECK(strstr(error, "maxPushConstantsSize") && strstr(error, "textureCompressionBC"));
    CHECK(strstr(error, "VK_EXT_depth_clip_enable") && strstr(error, "VK_EXT_robustness2"));
    CHECK(accepts(all | HEAP, NULL));
    CHECK(!accepts(base | HEAP, NULL));
    compat = MOBILE_COMPAT;
    CHECK(!accepts(base, NULL));
    CHECK(accepts(all, "textureCompressionBC"));
    compat |= MAINTENANCE_COMPAT;
    CHECK(accepts(SWAP, "textureCompressionBC"));
    CHECK(accepts(all, "nullDescriptor"));
    CHECK(accepts(all, "robustBufferAccess2"));
    CHECK(accepts(all, "depthClipEnable"));
    CHECK(!accepts(SWAP, "robustBufferAccess") && strstr(error, "robustBufferAccess"));
    CHECK(!accepts(SWAP, "depthClamp") && strstr(error, "depthClamp"));
    CHECK(!accepts(SWAP, "geometryShader"));
    CHECK(!accepts(all, "shaderClipDistance"));
    CHECK(!accepts(all, "G57") && strstr(error, "multiViewport") && strstr(error, "shaderCullDistance"));
    compat = LIMITED_D3D9;
    CHECK(!accepts(all, "G57") && strstr(error, "textureCompressionBC"));
    compat |= MOBILE_COMPAT | MAINTENANCE_COMPAT;
    CHECK(accepts(all, "G57"));
#define DXVK_FEATURE(group, name) CHECK(accepts(all, #name))
#include "../native/dxvk_limited.inc"
#undef DXVK_FEATURE
    CHECK(!accepts(all, "geometryShader"));
    limit = 127;
    CHECK(!accepts(all, NULL) && strstr(error, "maxPushConstantsSize"));
    limit = 256;
    api = VK_API_VERSION_1_2;
    CHECK(!accepts(all, NULL));
    api = VK_API_VERSION_1_4;
    CHECK(accepts(base, NULL));
    CHECK(!chain_error);
    return 0;
}
