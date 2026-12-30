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

## Live combat on the mall rooftop

We used a separate profile on the same tablet and entered mall_p via
CombatRooftops. In each run we moved forward for two seconds and let
the enemies attack. This build logged incoming damage and sampled
health without generating hits.

- With Invincibility enabled, both attackers together produced 157
  HighCaliber_Bullet events (35 each) and one Shove (50). Health was
  100 before every event and in every periodic sample.
- With all cheats off, seven bullet events were recorded. Health fell
  from 100 through 83, 66, 49, 32 and 15 to -2. Faith respawned at
  the checkpoint with 100 health.

The individual switches and a normally damaging landing still need
separate testing. The original save matched its backup after the test.

## Quick turns

The first 0.4.1 APK skipped quick-turn registration when achievements
were disabled. Build 20 registers UpdateRotation without achievement
callbacks. The published APK excludes test bindings and combat probes.
