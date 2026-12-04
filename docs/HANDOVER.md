# Handover — UniXNU cupid (iOS 27 on Xiaomi 12)

Status date: **2026-12-03**. The physical device was sold, so on-device work
stopped. This document is the single entry point for continuing the port from
the published repositories alone.

## Where everything lives

| Repository | Contents |
| --- | --- |
| <https://github.com/obaosp/UniXNU-cupid> | Device port: board, iPhone17,2 iOS 27 profile, prelink fixture, storage/owner/AppleKeyStore patches, CI, full research notes (`docs/research/`) |
| <https://github.com/obaosp/UniXNU-sm8450-common> | SM8450 SoC support: device trees, platform headers, UFS/PCIe/interrupt definitions |
| <https://github.com/obaosp/uefi-cupid> | EDK II firmware overlay for cupid (SM8450) |
| <https://github.com/obaosp/UniXNU-cupid/actions> | Build artefacts: kernel, payload, boot images, Data seed cache |

Pinned upstream revisions are in `board.toml`, `unixnu.lock`, `feeds.toml`, and
the workflow (UniXNU `82b847c4ac3f68a57024b3082ffa3a03442defd9`, firmware
`uefi-sheng`). Builds run on `macos-26` arm64 runners via
`.github/workflows/macos.yml`.

## What was achieved

Kernel bring-up is complete through the userland handoff:

- UEFI → UniXNU → raw-FAT payload (`CUPIDESP`) → DarwinBoot → XNU.
- arm64e kernel, 4 KiB pages, SM8450 CPU/interrupts, PAC/PAuth accepted.
- XnuPrelink fixture resolving the 24A446 imports against the iPhone17,2
  kernelcache; kernel reaches `bsd_init`.
- Native SM8450 UFS block driver; GPT + `SHNGROOT` manifest read from
  `userdata`; APFS **SystemOS** and **Data** volumes mount.
- Owner chain: `OWNER_CACHE_MOUNT`, `OWNER_UNION_SYSTEMOS`,
  `OWNER_DATA_MOUNT`, seeded `boot-manifest-hash`, dyld cache union.
- `load_init_program` → `/sbin/launchd` exec; AMFI process signature accepted.
- Watchdog launch policy (`_sheng_boot_watchdog_policy`) staged after the Data
  mount; boot-progress page over the cont-splash framebuffer.
- AppleKeyStore/`sheng-aks` keybag built into the final image (unverified on
  device; see below).

## Last verified device state

Verified image: `boot-v4-ios27-data.img`
(186,040,320 bytes, sha256 `3c3e9718e003ce013302c59988e732dbd93986e9dfc8aa879b6c0b1171ac41da`,
build run 45266488609, commit `0fc1f4e`).

Observed on the page:

1. `SystemOS mount returned` — pass.
2. `Data mount returned` — pass (data seed below).
3. Temporary watchdog launch policy staged.
4. `initproc failed to start -- exit reason namespace 2 subcode 0x105`
   (SIGTRAP / `brk` / `TRAP_BRKPT`): launchd traps **before `main`**.

The then-current hypothesis was the missing owned AppleKeyStore keybag. The
sheng OS 27 record names `AppleKeyStoreState` software key wrapping as a launchd
prerequisite. That work is committed (`7da4f3b`, `60b3b7f`, `93d4dc2`,
`f4f2bae`) and the image was built:

**Final (never booted) image:** `boot-v4-ios27-aks.img`
(186,040,320 bytes, sha256 `61c87644847e37e513e22426eacc0186900c0da6bda73b00885b18cd339813cd`,
run 45470466866, commit `a4d7c12`).

It adds `AppleKeyStoreState`, `package/KeyStoreProbe.cpp` with the
`boot_progress_ext` rows, `NativeKeyStoreEvents.cpp` in the source-storage
archive, `native_keystore_probe()` after the Data mount, and kernel args
`sheng-aks=1 sheng-aks-sls=3 offline-key-events=1 sheng-lite=1 sheng-log=1
sheng-smp=1 armcpu-spi-ipi=1 armcpu-self-ipi=1 sheng-disable-watchdogd=1`.

> **Keybag pin gap (fixed in the workflow).** UniXNU `82b847c` pins
> `AppleKeyStoreState` `42ff83e`, which answers the libaks state queries but
> has **no software key wrapping**. The `boot-v4-ios27-aks.img` above was built
> from that pin. `KeyStoreProbe.cpp` already defines `native_aks_device_id`,
> i.e. it was written for the wrapping version. The workflow detaches the
> submodule at `58e5461` (software key wrapping selectors 10/11/23/40/160) so a
> rebuild contains the intended keybag. **This pin has not been built or
> booted** — verify it before relying on it.

**So the first thing to test on any future device is whether that image clears
the `0x105` trap.** If it does not, the keybag was not the cause.

## Key artefacts and hashes

| Artefact | Value |
| --- | --- |
| Data seed UUID | `D6790D83-25CD-404A-A1D6-8D832EFA9FA2` |
| Data seed size / sha256 | 1,175,696 B / `5d73d66cdf102f4a12c6bb7ada2e2e01776ec38d2e1640d7157c8dd62fce7b24` |
| Data seed cache | Actions cache `cupid-data-seed-v1-24A446` |
| Payload | 184,549,376 B / `de2882a144d0328396e2b3e2af01f0565df384ce14c9dac22d5e508d89f13df9` |
| ADT `boot-manifest-hash` | `474b0ce444b41c5380e498960cc30c45f5abd2206808b3ba378278854a0ab90d80c1976832df570c55b8401b9bce093e` |
| Userdata image (owner-built) | 15,253,001,052 B / `ebd47808cc330df7375626b059f50ddd7607c4a7b195f104d7f630a6eed59c8e` |
| Cupid kernelcache | iPhone17,2 24A446, sha256 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95` |
| Display ABI fixture | `scripts/legacy-display-cupid-24A446.json`, vtable `0xfffffff0082d1ff0`, 379 slots, slide 0 |

Boot/progress notes: `docs/research/BOOT-2026-11-23-LAUNCHD-PAGE.md`,
`docs/research/SESSION-2026-11-23.md`, `docs/research/BUILD-45470466866.md`.

## Build system (important for fast iteration)

`.github/workflows/macos.yml` runs: resolve → Data seed restore/bind → XNU
build → prelink → package → firmware → payload → raw-FAT boot v4 → upload.

Three GitHub Actions caches keep reruns short:

- `cupid-xnu-v2-…` — XNU object tree **and** `tree/.cache/fakeroot` exported
  headers. Saved even when the kernel link fails. **Never drop `fakeroot`**:
  without it corecrypto fails on `pexpert/pexpert.h`.
- `cupid-pkg-v1-…` — package output; the package step is skipped on a hit.
- `cupid-fw-v1-…` — firmware `Build`; the EDK II build is skipped on a hit.

Cold build ≈ 25 min; warm rebuild ≈ 10–15 min. Keys include the Data seed UUID
and the pinned UniXNU/firmware revisions. To go further, add ccache/sccache
(content-addressed objects survive board edits) and split package+firmware into
a parallel job.

`scripts/requeue-on-capacity.sh` retries runs cancelled by macOS arm64 runner
capacity (a recurring failure mode).

## What remains

1. **Verify the AppleKeyStore image.** Boot `boot-v4-ios27-aks.img`; look for
   the keybag stages and whether launchd reaches `main`. If the `0x105` trap
   persists, next suspects are launchd's dyld cache mapping and its stderr.
2. **Display.** Adapt `upstream/UniXNU-sheng/scripts/build-gop-legacy-display-27.py`
   to `scripts/legacy-display-cupid-24A446.json`; replace the iPad display-kext
   range with cupid's `0xfffffff00a1778f0..0xfffffff00a19ab20`; drop sheng-only
   board drivers. Add `GopFramebuffer`, `CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y`,
   `offline-legacy-*`/`offline-mobile-graphics-*`. For a first software frame,
   publish an empty `IOAcceleratorES` (mondrian `0212`).
3. **Touch / backlight.** FTS over QUPv3 SE4 SPI (IRQ GPIO 21, reset GPIO 20);
   PM8550/PMK8550 backlight. Reuse sheng's input/backlight shape.
4. **GPU.** Adreno 730 at `0x3d00000`, GMU 730.1 `0x3d6a000`, SMMU `0x3da0000`.
   Retarget zizhan `PongAdreno`/`submit` NativeAdreno imports from SM8475 to
   SM8450 (negroni is the same SoC and is the value source); `PongMetal` /
   metal2vulkan for the Metal plugin. Do not copy SM8475 register/power values
   blindly.
5. **Finish userland.** If launchd starts, expect CoreFoundation/backboardd
   work before a homescreen; keep the boot-progress page as the diagnostic.

## Reference ports

- **sheng** (SM8550, A740): iOS 27 display, Metal, touch, backlight, keybag and
  the raw-FAT payload shape. The closest OS-27 reference.
- **zizhan** (SM8475, A730): homescreen in ~2 days on UniXNU-pong.
- **mondrian** (SM8475, A730): reuses Pong GPU with only timer offsets.
- **negroni** (SM8450, same SoC): iOS 16 SpringBoard, Metal in `backboardd`.
- **marble** (SM7475): the owner-cache/dyld/no-Data-mount failure mode.
- UniXNU porting docs: <https://unixnu.com/porting>, arm64e page.

## Owner-run boot commands (historical)

```bat
cd C:\platform-tools
fastboot devices
:: optional clean Data restore; wipes Android /data
fastboot -S 64M flash userdata "%USERPROFILE%\Downloads\cupid-unixnu\userdata-root.sparse.img"
:: fallback transfer size
::   -S 16M
fastboot reboot bootloader
fastboot boot "%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios27-aks.img"
```

The agent never ran `fastboot`; all device commands were owner-run.

## Notes on the research archive

`docs/research/` contains the complete session trail (89 notes): every build
ID, panic decode, prelink count, owner-chain experiment, data-seed fix and
display-ABI derivation. Start with `STATE.md` and `SESSION-2026-11-23.md`; the
`BUILD-*.md` files are chronological evidence.

Two scripts that lived outside the repositories were archived here:

- `docs/research/scripts/normalize-embedded-hunks.py`
- `docs/research/scripts/scan-sparse-apfs.py`
- `docs/research/scripts/requeue-on-capacity.sh`

`scripts/build-cupid-data-seed.py` and the display fixture are in the device
repository proper.
