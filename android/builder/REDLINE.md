# REDLINE feasibility review

Status as of 30 December 2026: research only. RunnerBuilder 0.4.1 has no online client.
[Upstream instructions](https://github.com/keku645/MirrorsEdge-Redline#updates)
require matching versions in a lobby and a MedgeNet account. The public
repository contains distribution documentation. We need an agreement with
the maintainer on a supported integration surface and update verification
before shipping an Android client.

## What changes between releases

Use the update.json assets from [1.0.4](https://github.com/keku645/MirrorsEdge-Redline/releases/tag/v1.0.4)
and [1.0.5](https://github.com/keku645/MirrorsEdge-Redline/releases/tag/v1.0.5).

    python android/builder/redline_diff.py old/update.json new/update.json

The tool compares two local inventories by the SHA-256 values they declare.
It does not authenticate manifests, download files or enable multiplayer.
For 10004 to 10005 the changes are MEMultiplayer.dll, MEMultiplayer.u and
ten localization files. The xinput1_3.dll entry did not change.
Runner's rt_dinput.c supplies its own XInput entry points and rt_physx_support.c
stubs several Winsock functions including connect. Copying these Windows
binaries to Binaries cannot supply a working Android backend.

## Proposed release contract

1. Ask upstream for an ARM64 client or source/SDK, a test lobby, supported
   protocol versions, update verification keys and permitted distribution.
2. Keep the network client in a separately launched clean game process.
   Do not load single-player modifiers there. Keep saves, configs and mod
   assets isolated from the campaign. Preserve upstream integrity checks.
3. Maintain an approved compatibility list keyed by Runner client ABI,
   base game hash, REDLINE serial and manifest digest. Verify both the
   upstream signature and approval before consuming an update. Use only one
   updater. Upstream documents MEMultiplayer.noupdate for Windows.
4. Stage approved data in a versioned directory, verify sizes and hashes,
   then switch the active version between sessions. Keep the last working
   copy. Treat scripts, DLLs and unknown paths as requiring explicit review.
   Native client changes may require an APK update.
5. On mismatched lobby versions, disable online entry with a clear update
   message. Keep solo playable without a network. Never force a downgrade
   to join a server or silently substitute a different protocol.

First milestone: an authorized test client that can log in, list a test
lobby and negotiate a matching version before any gameplay work.
