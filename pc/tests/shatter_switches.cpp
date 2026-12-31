// Standalone test of the environment switch rules in pc/shatter/shim/switches.h. No other sources are needed.
// Build once as is and once with -D__ANDROID__ (or the SHATTER_* flags) to check both platforms' values.
#include "switches.h"

#include <cstdio>

static int failures;
#define CHECK(expression) \
    do { if (!(expression)) { std::printf("FAILED line %d: %s\n", __LINE__, #expression); ++failures; } } while (0)

int main() {
    using namespace shim;

    // PXSHIM_FLUID / PXSHIM_CLOTH: the bridge and the hosted fluid must agree, so "0" is off as well as "off".
    CHECK(switchOff("off"));
    CHECK(switchOff("0"));
    CHECK(!switchOff(""));
    CHECK(!switchOff("ours"));
    CHECK(!switchOff("ours-all"));
    CHECK(!switchOff("1"));

    // ME_PC_SHATTER: explicit values mean the same everywhere; unset and other text follow the platform.
    CHECK(shatterWanted("1"));
    CHECK(!shatterWanted("0"));
    CHECK(!shatterWanted("00"));
    CHECK(shatterWanted("") == (SHATTER_DEFAULT_ON != 0));
    CHECK(shatterWanted("true") == (SHATTER_DEFAULT_ON != 0));
    CHECK(shatterWanted("2") == (SHATTER_DEFAULT_ON != 0));

    // PXSHIM_THREADS: a positive request is used up to the limit.
    CHECK(poolSize("1", 8) == 1);
    CHECK(poolSize("2", 1) == 2);
    CHECK(poolSize(SHATTER_MAX_THREADS >= 4 ? "4" : "1", 8) == (SHATTER_MAX_THREADS >= 4 ? 4u : 1u));
    CHECK(poolSize("1000", 8) == (unsigned)SHATTER_MAX_THREADS);

    // Unset, 0, negative or not a number: automatic, between 1 and the automatic limit.
    const unsigned limit = SHATTER_AUTO_MAX_THREADS;
    const unsigned hardware[] = {0, 1, 2, 3, 4, 6, 8, 10, 12, 16, 24, 64};
    const unsigned spare[] = {1, 1, 1, 1, 1, 2, 3, 4, 5, 7, 11, 31};
    for (unsigned i = 0; i < sizeof hardware / sizeof *hardware; ++i) {
        const unsigned expected = spare[i] < limit ? spare[i] : limit;
        CHECK(poolSize("", hardware[i]) == expected);
        CHECK(poolSize("0", hardware[i]) == expected);
        CHECK(poolSize("-3", hardware[i]) == expected);
        CHECK(poolSize("auto", hardware[i]) == expected);
    }

#ifdef __ANDROID__
    // Android 0.3.8 behaviour: opt-in, Auto 1-3, at most 4.
    CHECK(SHATTER_DEFAULT_ON == 0 && SHATTER_AUTO_MAX_THREADS == 3 && SHATTER_MAX_THREADS == 4);
    CHECK(!shatterWanted(""));
    CHECK(poolSize("", 8) == 3);
    CHECK(poolSize("", 16) == 3);
    CHECK(poolSize("8", 8) == 4);
#endif

    std::printf("switches: default %s, auto limit %u, limit %u: %s\n", SHATTER_DEFAULT_ON ? "on" : "off",
                (unsigned)SHATTER_AUTO_MAX_THREADS, (unsigned)SHATTER_MAX_THREADS, failures ? "FAILED" : "ok");
    return failures ? 1 : 0;
}
