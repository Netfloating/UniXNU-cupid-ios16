# UniXNU cupid — iOS 16.5 / iPhone X on Xiaomi 12

Source-level adaptation that retargets the [UniXNU-cupid](https://github.com/obaosp/UniXNU-cupid)
SM8450 board bring-up from iOS 27 / iPhone17,2 to **iOS 16.5 (20F66)** with an
**iPhone X (iPhone10,3 / D22AP)** identity.

> This is a bring-up attempt, not a finished port. No kernel build, image
> assembly or on-device boot was performed in the environment that produced
> this repository. Expect compile errors and panics; the first measurable
> milestones are listed below.

> **Progress (2026-12-17):** the board now boots on a real Xiaomi 12 through
> UEFI -> UniXNU -> DarwinBoot -> XNU early boot; v28 reaches the
> `NATIVE_UFS root check` and only lacks an iOS root manifest on `userdata`.
> Boot-chain milestones, OSMetaClass DB, 8796 display ABI and all test images
> live in <https://github.com/Netfloating/cupid-ios16-progress>.

## What was reused and what changed

| Area | Source | Change |
| --- | --- | --- |
| Hardware / firmware / UFS registers | `UniXNU-cupid` | Kept: `dts/cupid.dts`, `drivers/ShengUfs/`, `firmware/Platforms/Xiaomi/cupidPkg/`, measured userdata extents |
| OS profile | `UniXNU-NX769J` `os-profiles/ios-16.5-20F66` | Copied verbatim except the prelink wrapper name; 20F66 IPSW pins, XNU 8796.101.5 prelink constants, D22AP ADT, trust caches |
| XNU patches | `UniXNU-NX769J/patches/xnu` | Copied as `patches/xnu-8796/`; cupid UFS/stack/diagnostic patches appended. All **70 patches apply in order** to a clean xnu-8796.101.5 tree (checked with `git apply` locally). |
| Storage bindings | `UniXNU-NX769J/scripts` | `build-storage-bindings.py` + `prelink-storage-bindings.json` replace the iPadOS 27 source-storage path |
| Kernel config | both | New `configs/cupid_ios16_defconfig`; owner-chain, source-storage and AppleKeyStore knobs removed, 8796 trust-cache/UFS path enabled |
| Boot arguments | `UniXNU-cupid` | iOS 27-only arguments removed; `ipad_identity = false`, `cpu_regs = 0`, `psci_method = smc` added |

The XNU version is deliberately **8796.101.5**: it is the closest public drop
to Darwin 22.5.0 and is the train used by the community iOS 16 ports. Mixing
20F66 userland with the 24A446 / xnu-12377 kernel is not viable.

## Prerequisites

* A UniXNU checkout next to this repository (`../UniXNU`).
* `iPhone10,3,iPhone10,6_16.5_20F66_Restore.ipsw` supplied locally. Restore
  images and trust caches are not redistributable and are not in this repo.
* For a full image: a `uefi-sheng` checkout with `firmware/` copied in, the
  platform seed `UNIXNU_UNIQUE_CHIP_ID` and a Data seed.
* For the kernel build: a toolchain that can build XNU 8796 Mach-O targets
  (Linux with `scripts/linux/setup-toolchain.py`, or macOS/Xcode).

## Host build

```bash
git clone https://github.com/UniXNU/UniXNU ../UniXNU
scripts/install-os-profile.sh ../UniXNU

cd ../UniXNU
./unixnu defconfig cupid_ios16_defconfig -D ../UniXNU-cupid-ios16
./unixnu fetch -D ../UniXNU-cupid-ios16
./unixnu status --json -D ../UniXNU-cupid-ios16
./unixnu tree -D ../UniXNU-cupid-ios16

# Point at a locally stored 20F66 restore image
./unixnu build kernel -D ../UniXNU-cupid-ios16 \
  --ipsw /path/to/iPhone10,3,iPhone10,6_16.5_20F66_Restore.ipsw
```

`unixnu status --json` should report `ios-16.5-20F66`, the full 8796 patch order
and every selected component at its pinned revision. The checked-in
`unixnu.lock` is provisional (derived from `feeds.toml`, the OS profile and the
component catalog); `fetch` could not be completed in the generating
environment because of network/proxy errors, so regenerate and commit the lock
on a machine with reliable GitHub access.

Full images:

```bash
scripts/package.sh --os ios-16.5-20F66 --uefi ../uefi-sheng \
  --ipsw /path/to/iPhone10,3,iPhone10,6_16.5_20F66_Restore.ipsw
```

## Bring-up order and current limits

1. **Kernel link + prelink.** The 20F66 kernelcache pins and the Libm literal
   pool are verified by `scripts/emit-prelink-cupid.py`. `early_security_init`
   is intentionally unset: the AMFI `__TEXT_EXEC` hook address for this
   kernelcache has not been measured and version-bound addresses must not be
   copied from other profiles.
2. **UFS root.** ShengUfs (waipio-adapted) drives the SM8450 controller; the
   190 storage slots are bound statically from the 20F66 kernelcache. The OS
   volume UUID in `board.toml` was measured for the reference image and must be
   re-read from this board's userdata image before flashing.
3. **Display / touch / GPU.** Not implemented. cupid has a 1080x2400 DSI panel,
   an FTS SPI touch controller and Adreno 730; the catalog drivers target other
   hardware, so those config flags remain off. The first useful observation is
   the UEFI framebuffer plus serial/panic-screen logs.
4. **Identity mismatch.** iPhone X advertises 2436-point artwork and an A11
   feature set. cupid's panel and SoC differ; UI geometry and power work are
   board-level follow-ups.

See `porting.toml` for the structured per-area record and `docs/research/` for
the inherited cupid hardware evidence.

## License

BSD-2-Clause-Patent, matching the upstream device repositories.
