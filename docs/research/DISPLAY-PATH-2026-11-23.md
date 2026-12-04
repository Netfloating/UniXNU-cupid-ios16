# Display / GPU path for cupid — references and next inputs (2026-11-23)

## What is already proven on cupid

- The boot-progress page draws through the ABL scanout buffer
  (`_boot_progress_panic_vinfo`, `ml_io_map_wcomb`). Firmware GOP/scanout and
  the 8-bit framebuffer handoff work.
- The kernel reaches launchd; no display/backboardd path is started yet.

## References (cross-checked)

| Device | SoC / GPU | What it proves | Source |
| --- | --- | --- | --- |
| sheng | SM8550 / A740 | OS 27 display + Metal recipe: `CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y`, `build-gop-legacy-display-27.py`, `legacy-display-24A446.json`, `GopFramebuffer`, `Adreno740`, `AdrenoMetal`, `offline-legacy-*` args | `upstream/UniXNU-sheng` |
| zizhan | SM8475 / A730 | iPadOS 18 homescreen, A730 render, touch. `drivers/PongAdreno` imports NativeAdreno under `submit/` and adapts A730 SQE/GMU/ZAP, SM8475 clocks/power/SMMU; `drivers/PongMetal` Metal plugin; `zizhan_ipados18_gpu_defconfig` uses `CONFIG_XNU_PONG_ADRENO_PLATFORM=y`, `PONG_POWER=y` | `qiumochen/UniXNU-zizhan` |
| mondrian | SM8475 / A730 | Display first-frame + empty `IOAcceleratorES` stub (`0210`..`0213`) so SpringBoard presents before the GPU; K60 panel 1440x3200 native canvas | `mzyxsl/UniXNU-mondrian` |
| negroni / iOSPlus10 | SM8450 / A730 | Same SoC as cupid: iOS 16.7.16 SpringBoard + touch/CPU; iOSPlus10 records Metal composition in `backboardd` (4.5–8 ms command buffers, up to 83 fps) | `pawlickerr/UniXNU-negroni`, `akshaynexus/iOSPlus10` |

## Critical mismatch: the display ABI fixture is per kernelcache

The sheng display builder
`upstream/UniXNU-sheng/scripts/build-gop-legacy-display-27.py` reads
`legacy-display-24A446.json` and checks its `kernelcache_sha256`. That fixture
is for the iPad17,3 (j820ap) 24A446 kernelcache,
`38e6d9fa5f789b8228f4617ef4c6d2a3fd8ab564abdc9b62920f1db53fc1780a`.

Cupid is the iPhone17,2 (d94ap) 24A446 kernelcache,
`fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`
(the same hash as `patches/xnuprelink/fileset-cupid-24A446-symbols.json`).
Do **not** reuse the iPad fixture: its `IOMobileFramebufferLegacy` vtable and
bindings are collection addresses from the iPad fileset.

The cupid prelink fixture has no `IOMobileFramebuffer` symbols (it only binds
158 kernel functions and 26 data anchors). A cupid display fixture must be
derived from the iPhone17,2 24A446 kernelcache with the UniXNU display audit /
`build/xnu-prelink/*candidate.macho` path described in
`upstream/UniXNU/docs/porting/display.md` and `migration.md#build-inputs`.

## Next display steps (once launchd/Data are alive)

1. Derive the iPhone17,2 24A446 `IOMobileFramebufferLegacy` ABI record and
   replace the iPad `legacy-display-24A446.json` with the cupid record.
2. Vendor/adopt the sheng display recipe:
   `GopFramebuffer`, `build-gop-legacy-display-27.py`, `AdrenoMetal`, and the
   `offline-legacy-*` / `offline-mobile-graphics-*` kernel args; enable
   `CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y`.
3. For the first frame without the GPU, use the mondrian pattern: publish an
   empty `IOAcceleratorES` (no `MetalPluginName`) so backboardd composes a
   software frame while the A730 path is unfinished.
4. For the A730, start from zizhan `drivers/PongAdreno` (A730 SQE/GMU/ZAP,
   NativeAdreno import) and retarget SM8475 clocks/power/SMMU/GMU values to
   cupid SM8450; reuse `PongMetal`/metal2vulkan for the Metal plugin.
5. Touch/backlight: cupid FTS + L3 panel need their own input/brightness
   records; the sheng `ShengHidInput` / `AppleARMBacklight` examples are the
   starting points.

## Panel facts to collect from the live device

- GOP base/size/stride/pixel format (boot-progress page already uses it).
- Panel resolution, DSI mode (command/video), DSC, refresh, backlight
  controller/I2C/PWM, touch controller and reset GPIOs.
- `/proc/iomem` reserved display/GPU/SMMU windows and the GPU firmware
  (`a730_sqe.fw`, `gmu_gen70000.bin`, `a730_zap.*`) provenance.

## Boot image state

- `boot-v4-ios27-owner-fix.img`: 186,040,320 B, sha256
  `89830b95da85f4c3202261081582db2c8fcbef76b4d01a3844cfea3066dac9e6`.
- Data/SystemOS image build `45236970528` (`c722846`) was queued.

## Local ABI investigation (2026-11-23)

- Decoded both 24A446 kernelcaches locally with the Python `lzfse` module:
  - cupid iPhone17,2: `.artifacts/ipsw-local/ipsw/24A446/kernelcache.decompressed`,
    sha256 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`.
  - sheng iPad17,3: `.artifacts/ipsw-local-ipad/ipsw/24A446/kernelcache.decompressed`,
    sha256 `38e6d9fa5f789b8228f4617ef4c6d2a3fd8ab564abdc9b62920f1db53fc1780a`.
- Both are **stripped** kernelcaches: no top-level or per-kext `LC_SYMTAB`.
  `com.apple.iokit.IOMobileGraphicsFamily` is a fileset entry with
  `__TEXT_EXEC`/`__DATA_CONST` but zero symbols.
- The iPad fixture's vtable at `0xfffffe0008368e48` is a chained-fixup pointer
  array; the first entries decode to the fixture's `slots` targets. Its
  generic slots live in `com.apple.kernel.__TEXT_EXEC`, not the display kext.
- A simple 32-byte sequence search is not unique (common prologues), so the
  cupid display record needs the XnuPrelink shape matcher
  (`fileset_match.py`/`fileset_shape.py`) between the iPad and iPhone
  kernelcaches, or the official qualified prelink candidate + audit path from
  `docs/porting/display.md` and `migration.md#build-inputs`.

## Immediate order

1. Boot `boot-v4-ios27-owner-fix.img`; confirm `SystemOS mount returned`.
2. Stage `boot-v4-ios27-data.img` from run 45236970528 (requeued after a
   macOS arm64 runner-capacity cancellation) and confirm Data mount/launchd.
3. Only then enable the display recipe; derive the cupid display ABI first.
