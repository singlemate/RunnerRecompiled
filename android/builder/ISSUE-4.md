# Issue 4 • single-player validation

Lenovo TB322FC, Android 16, supported GOG build, Prologue checkpoint, 30 December 2026.

A temporary test build sent damage events through the game's own
TdPlayerPawn.TakeDamage script. The test read Health immediately before
and after each call, before regeneration. Each request used 50 damage.
The source controller was the local player. This tests the handler, not
enemy aiming, hit detection, landing thresholds or scripted kills.

| Damage class | Cheats off | Invincibility on |
| --- | --- | --- |
| TdDmgType_Bullet | 100 → 50 | 100 → 100 |
| DmgType_Fell | 88 → 38 | 100 → 100 |
| DamageType | 100 → 50 | 100 → 100 |

Three boosted jumps followed by landing on the same roof caused no damage
in either configuration. They do not establish protection. Falling off the
building returned the player to the checkpoint with invincibility on.

The 0.4.1 release skipped quick-turn registration when achievements were
disabled. The local fix registers UpdateRotation without achievement callbacks.
The test APK for normal play excludes both the jump boost and artificial hits.
Retest against enemy gunfire and a damaging landing during normal play before
claiming coverage for those scenarios. The independent switches were not
tested in isolation.
