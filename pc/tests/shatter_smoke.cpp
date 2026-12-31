// Standalone solver test. Link with the same solver objects used in libmepc.so.
#include "solver/fluid/fluid.h"
#include "solver/fluid/thread_pool.h"
#include "solver/cloth/cloth.h"
#include <cmath>
#include <cstdio>
#include <cstring>

static pxr::ThreadPool* workers;
static void run(size_t n, void (*fn)(void*, size_t), void* context) {
    workers->run(n, fn, context);
}

int main() {
    std::vector<pxr::Vec3> initial, reference;
    for (int i = 0; i < 2048; ++i)
        initial.emplace_back((i % 16) * .019f, ((i / 16) % 16) * .019f, 1 + (i / 256) * .019f);
    for (unsigned threads = 1; threads <= 4; ++threads) {
        pxr::ThreadPool pool(threads);
        workers = &pool;
        pxr::Fluid fluid(pxr::FluidParams{});
        fluid.setParallelFor(run);
        if (fluid.addParticles(initial, std::vector<pxr::Vec3>(initial.size())) != initial.size()) return 1;
        for (int i = 0; i < 30; ++i) fluid.step(1.f / 120, {0, 0, -9.81f}, std::vector<pxr::StaticShape>{});
        const auto& result = fluid.positions();
        if (result.size() != initial.size() || result.front().z >= initial.front().z) return 2;
        for (auto v : result)
            if (!std::isfinite(v.x) || !std::isfinite(v.y) || !std::isfinite(v.z)) return 3;
        if (threads == 1) reference = result;
        else if (std::memcmp(reference.data(), result.data(), result.size() * sizeof(pxr::Vec3))) return 4;
        std::printf("fluid threads=%u particles=%zu z=%.6f\n", threads, result.size(), result.front().z);
    }

    std::vector<pxc::V3> vertices{{0,0,1}, {1,0,1}, {0,1,1}, {1,1,1}};
    pxc::Cloth cloth(pxc::ClothParams{}, vertices, {0,1,2, 1,3,2}, vertices);
    cloth.pinHard(0, vertices[0]);
    cloth.pinHard(1, vertices[1]);
    for (int i = 0; i < 60; ++i) cloth.step(1.f / 120, {0,0,-9.81f});
    const auto& x = cloth.pos();
    if (x.size() != 4 || x[0].z != 1 || x[1].z != 1 || !(x[2].z < 1 && x[3].z < 1)) return 5;
    std::printf("cloth pinned=%.6f free=%.6f\n", x[0].z, x[2].z);
    return 0;
}
