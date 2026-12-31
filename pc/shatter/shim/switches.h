// RR port: how the environment switches are read, in one place for every platform of the port. Pure functions of the
// switch text (shim::env gives "" for an unset variable), so pc/tests/shatter_switches.cpp checks them without the game.
//
// Per-platform defaults, each one a build flag (-DSHATTER_...=n):
//   SHATTER_DEFAULT_ON        ME_PC_SHATTER unset: 0 on Android (opt-in from the launcher), 1 elsewhere
//   SHATTER_AUTO_MAX_THREADS  most pool threads without PXSHIM_THREADS: 3 on Android (room for the game, rendering and
//                             audio on mobile), 8 elsewhere
//   SHATTER_MAX_THREADS       most pool threads PXSHIM_THREADS may ask for: 4 on Android, 16 elsewhere
#pragma once

#include <stdlib.h>
#include <string.h>

#include <algorithm>

#ifndef SHATTER_DEFAULT_ON
#ifdef __ANDROID__
#define SHATTER_DEFAULT_ON 0
#else
#define SHATTER_DEFAULT_ON 1
#endif
#endif
#ifndef SHATTER_AUTO_MAX_THREADS
#ifdef __ANDROID__
#define SHATTER_AUTO_MAX_THREADS 3
#else
#define SHATTER_AUTO_MAX_THREADS 8
#endif
#endif
#ifndef SHATTER_MAX_THREADS
#ifdef __ANDROID__
#define SHATTER_MAX_THREADS 4
#else
#define SHATTER_MAX_THREADS 16
#endif
#endif

namespace shim {

// PXSHIM_FLUID / PXSHIM_CLOTH: "off" and "0" leave that effect to the lifted core; unset or anything else hosts it.
inline bool switchOff(const char* value) { return !strcmp(value, "off") || !strcmp(value, "0"); }

// ME_PC_SHATTER: "1" is on and a value starting with '0' is off on every platform; unset or any other text is the
// platform's default.
inline bool shatterWanted(const char* value) {
  if (value[0] == '0') return false;
  if (!strcmp(value, "1")) return true;
  return SHATTER_DEFAULT_ON != 0;
}

// PXSHIM_THREADS: the solver pool's size, caller included. A positive number is used up to SHATTER_MAX_THREADS; unset,
// 0 or text that is not a number is automatic: about half the hardware threads minus one for the game thread, between
// 1 and SHATTER_AUTO_MAX_THREADS (16 hardware threads -> 7, 8 -> 3, 4 -> 1 with a limit of 8).
inline unsigned poolSize(const char* value, unsigned hardwareThreads) {
  const int requested = atoi(value);
  if (requested > 0) return (unsigned)std::min(requested, (int)SHATTER_MAX_THREADS);
  const unsigned spare = hardwareThreads / 2 > 1 ? hardwareThreads / 2 - 1 : 1u;
  return std::max(1u, std::min((unsigned)SHATTER_AUTO_MAX_THREADS, spare));
}

}  // namespace shim
