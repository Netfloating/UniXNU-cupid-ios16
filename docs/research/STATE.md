# PROJECT STATE — UniXNU cupid (read this first)

Last updated: 2026-11-14, after wiring the UFS source-storage runtime (build 43580022621).

## Goal

Fully port **UniXNU** to the **Xiaomi 12 (`cupid`, Qualcomm SM8450, waipio v2)**
booting **iOS 27.0.1 (24A446, arm64e, iPhone17,2 / D94AP profile)**, not
iPadOS. Treatment of this file: authoritative session memory. Update it before ending a turn that changes state. Read it at the start of every turn.

## Current state (2026-11-12)

- **iOS 27 is the only target.** `board.os_profile = ios-27.0.1-24A446`,
  `cupid_ios27_defconfig`; the iOS 26 profile/config/fixture are removed.
- The sheng recipe is upstream XnuPrelink `fixtures/fileset-24A446-symbols.json`
  (**156 functions / 29 data / 1 site**), not a shim list.
- Our fixture `patches/xnuprelink/fileset-cupid-24A446-symbols.json` has
  **153 reviewed anchors + 13 `vnop_*_desc` data**: the 129 retargets, the
  image4/dlXk/csblob/zone/vtable/proc bindings from the boot panics, and the 2
  `_unixnu_*` shims.
- Current CI prelink: **36 stubbed targets / 36 sites**, **17 missing / 18
  sites** (all data), `--allow-missing`. The kernel passes every remaining
  import stub and reaches BSD init.
- Previous iOS 27 image (`25795301…`, build `43268206745`) reached
  `Image4::start`; the first panic is decoded in
  `notes/PANIC-2026-11-12-IOS27.md`. The current staged image is the
  `43284188162` one above.
- Third panic used a stale x30; decoded from the IOCPU method table at
  0x7ef4000 to `IOCPU::setProperty(OSSymbol*, OSObject*)` (0xb33efa4), bound
  in `a4a63a4`. Build `43296559153` succeeded with **36 stubbed / 17
  missing**, image sha256
  `2166ad71990d8848168e7a6bbeb141d5b2e860479253a769ee76d10382288c1f`,
  staged as `boot-v4-ios27.img` and verified
  (`notes/BUILD-43296559153.md`).
- Second panic (sandbox → `zone_require_ro`) bound in `3af0522`; build
  `43289676551` (152 entries) succeeded with **37 stubbed / 17 missing**,
  image sha256 `c7dc1c5abef862a8a61e38a4392ecf1a39b28dcb18bc27e805f4e9f39bcbf83c`,
  staged as `boot-v4-ios27.img` and verified (`notes/BUILD-43289676551.md`).
- Build `43284188162` (commit `a36ad0b`, 151 fixture entries / 148 anchors)
  succeeded: **39 stubbed / 17 missing**, image 186,044,416 bytes, sha256
  `e3c917a4949ee3186ce575f2307a4d607e2e021dcd63068229d23ec1c66545cd`,
  staged as `boot-v4-ios27.img` and verified (`cmp` identical). Record:
  `notes/BUILD-43284188162.md`. It binds the Image4 v2/dlxk pair, the
  csblob/leaf imports, the three upstream fixture matches,
  `ml_get_max_cpu_number` and `proc_name`.
- **Root/UFN milestone (2026-11-12 21:31):** the kernel panics in
  `IOKitBSDInit.cpp` with "Failed to mount root device". No root `IOMedia`
  appears because `CONFIG_XNU_NATIVE_UFS` is unset and `package/Sm8450Ufs` is
  only headers/tests; the iOS 27 `SHNGROOT` userdata image is also not
  installed. See `notes/ROOT-UFS.md`.
- **UFS adopt/read test:** `patches/xnu/ufs-read.patch` reuses the firmware
  request list, issues TEST UNIT READY and reports OCS/response/SCSI. Build
  `43466961239` (`a46c9c7`) staged `boot-v4-ios27-ufsread.img` (sha
  `bb9056ff…`) aborted on a 16-byte memset store at the mapped list+0x40
  (`unixnu_zero32` now uses 32-bit stores); build `43492154035` (`4c3f077`) staged a retry but it hung after the
  loader and the watchdog reset the phone; the TUR never completed. `ec7407e`
  adds the UFS SMMU stream-0x60 bypass; build `43499131082` raised an SError from the SM8550 SMMU writes. `a4532f6`
  removes them, wakes the device (SSU to LUN 0xD0), dumps UIC and reruns TUR;
  build `43505275141` (SSU wake + UIC, no SMMU) hung/reset like before.
  Mainline sm8450.dtsi shows the UFS SMMU stream is **0xe0**, not the SM8550
  0x60; `e25eba0` re-adds the SMMU bypass with 0xe0; build `43510308708` **worked**: SSU and TUR returned OCS=0/SCSI=0, UIC
  clean, stream 0xe0 SMMU configured. `484b952` adds READ(10) of the GPT
  header and userdata LBA; build `43515517020` **proved block DMA**: GPT `EFI PART`, entries LBA 2,
  64 entries, userdata LBA read OCS/SCSI 0, SMMU stream 0xe0. The userdata is
  still Android data; the iOS image is not flashed. The next work is the
  SourceStorage window publication (notes/UFS-PROBE-2026-11-13.md).
- **Window publication build:** the SM8450-adapted `drivers/ShengUfs` and the
  sheng `SourceStorage` runtime (`SourceStorage.cpp`,
  `SourceRootPolicies.cpp`, `SourceRootBinding.cpp`, `Boot*`/firmware
  sources) are vendored. `patches/xnu-12377/source-storage-runtime.patch`
  calls a weak `native_source_storage_start()` after `vfsinit()`; its hunk
  must keep the upstream context (`vfsinit();` then `#if DEVELOPMENT ||
  DEBUG`) because the arch probe patch inserts that block. The build uses
  dummy `scripts/policies/cupid-27.0.1-24A446` and forces
  `NATIVE_VERIFIED_BLOCK=0`. Archive wiring: `component:ShengUfs` is required
  in `[kernel] archives`; `CONFIG_XNU_EXTRA_LD_ARCHIVES` must stay unset
  (`XNU_NATIVE_UFS=1` already force-loads the archive). Boot args:
  `native-source-storage=1 native-ufs-root=1`. `RamBlock` is selected too
  (the runtime compiles `drivers/RamBlock/NativeRamBlock.cpp`), and the dummy
  policy directory uses the `ipados-27.0.1-24A446` name because the builder
  globs `scripts/policies/*24A446` and UniXNU's own directory is already
  there. The unverified publication gate (`validate()` and the signed-UUID
  wait) is opened in `NativeUfs.cpp`, `native_ufs_block_authenticates` has a
  real "not a UFS window" definition in the unverified branch, and the
  runtime is minimal: the full sheng diagnostic sources are in
  `package/sheng-full/`, while top-level stubs avoid the sheng board-page
  symbols (ArmCpu SPI mask, GPU/GOP/touch rings, BootProgress counters,
  loader release) whose weak-import addresses are hard arm64e auth-pointer
  relocations. `feeds.toml` pins `refer/IOStorageFamily` at 7edb88fb, the
  header revision the upstream source-storage builder hardcodes. Build
  `43589690669` (`61bd11e`) **succeeded**: 153 anchors/150 matched, 36
  stubbed/17 missing with `--allow-missing`, image 186,044,416 bytes, sha256
  `1c51b8b19be88aa698b8ac319fede8f2a5a41de4fb1ba5a7c1eef933f25f4fc2`,
  staged on the Windows side as
  `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios27-ufsroot.img`.
- **First hardware boot (2026-11-14):** the runtime started but panicked in
  `___bzero`'s `dc zva` from `NativeUfs::hostContiguous` (the write-combine
  request-list buffer is non-cacheable). Fixed in `c804993` by zeroing with
  `zero32` and skipping `dc civac` for the list. Build `43592366231`
  (`c804993`) succeeded and staged the replacement image, sha256
  `3c7a2335b111269a2d6bf9fded76cc447e5a819316f009e957e825d5df53c1e5`.
- **Second hardware boot:** the `dc zva` fix worked; the runtime reached
  NOP OUT and faulted on clang-merged 8-byte UTRD stores at offsets
  4/12/20 in the non-cacheable write-combine request list. `6ea9884` makes
  the UTRD/UCD dword views volatile (separate 32-bit stores). Build
  `43595399579` succeeded and staged the replacement image, sha256
  `5088a9596abf8c2221b85d7c1778153083b70ea59e5a4159a14a4f61f084d6b7`.
  The compiled `hostIssue` now has eight separate `str wzr` writes at
  offsets 0..0x1c.
- **Third hardware boot (2026-11-14):** build `43595399579` reached the
  expected `SourceStorage: UFS start failed (root step 3: root manifest
  rejected)`. The controller, GPT, `userdata` LBA 3170304 read and manifest
  parser all work; Android ext4 has no `SHNGROOT`. The iOS 27
  `build/userdata-root.img` is now staged on the Windows side
  (`%USERPROFILE%\Downloads\cupid-unixnu\`, sha256
  `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`).
- **Post-flash boot:** userdata was flashed (sparse image) and the runtime
  published the windows; the original APFS kext then called the stubbed
  `_zfree` wrapper (`0xfffffff00ac475f4`). Added a reviewed fixture binding
  (154 anchors; prelink 35 stubbed, was 36). Build `43623538134` (`bbe37c6`)
  staged the new image, sha256
  `6de138bd370a1e4bd2d252dab913e96c6608f01e3d21a8396a7ffea2a05470db`.
  Next: boot it; see `notes/PANIC-2026-11-14-UFSROOT.md`.
- **Userdata flashing:** fastboot 37 `std::bad_alloc` on the 16 GiB raw
  image, so the verified Android-sparse conversion was used
  (`userdata-root.sparse.img`, 15,253,001,052 bytes, sha256
  `ebd47808cc330df7375626b059f50ddd7607c4a7b195f104d7f630a6eed59c8e`;
  expands to raw sha256
  `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`).
  The flash succeeded.
- **Android return:** wipe userdata (and metadata where present) with
  `fastboot -w` or recovery factory reset; Android recreates `/data`, the
  system/super partitions are untouched.
- **Earlier planned next step (superseded):** owner-run flash of the verified Android-sparse conversion
  `userdata-root.sparse.img` (15,253,001,052 bytes; sha256
  `ebd47808cc330df7375626b059f50ddd7607c4a7b195f104d7f630a6eed59c8e`;
  expands to the raw image sha256
  `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`),
  because fastboot 37 hit `std::bad_alloc` on the 16 GiB raw file. Then boot
  the same `boot-v4-ios27-ufsroot.img`.
- **UFS probe result (2026-11-13):** firmware left UFS powered/clocked/enabled
  (`HCE=1`, `RSR=1`, UFSHCI 3.0, request list `0xff12f000`); the SM8450 GCC
  offsets are correct. See `notes/UFS-PROBE-2026-11-13.md`.
- **Storage work started:** `patches/xnu/ufs-probe.patch` reads the SM8450 GCC
  and UFSHCI state and panics with the values; `unixnu-ufs-probe=1` is set for
  the diagnostic image. The first probe image `43316884744` had no `unixnu-ufs-probe=1` on the
  command line (the edit matched a quoted key; board.toml uses a bare
  `kernel_args`), so it went straight to root mount. `ffeffee` adds the arg; build `43389189012` staged the corrected probe image
  `boot-v4-ios27-ufsprobe.img` (sha
  `2c9a20d3ca0eb1e502db3a12b099881cb575c6562e57ddb371725700ab0b8669`), and the
  arg was confirmed in the native kernel, boot.img and payload.img.
  `.github/workflows/userdata.yml` builds the iOS 27 userdata image on macOS
  and uploads it in two chunked artifacts. The first userdata run
  (`43315159441`) resolved iPadOS and was deleted; the corrected run `43320274916` failed at the obsolete 0003 patch;
  `d4514c6` drops it and run `43320573851` succeeded: the iPhone17,2 24A446
  userdata image is assembled at `build/userdata-root.img` (16,247,685,120
  bytes, sha `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`),
  both window hashes match the `[root]` pins. Do not flash until the UFS
  driver works; it overwrites Android `/data` and C: has only ~17 GiB free.
- Analysis: `notes/IOS27-SHENG.md` (sheng recipe, data retarget, generic
  4 KiB/T0SZ/dyld/stack hunks, relevant UniXNU docs). Build records:
  `notes/BUILD-43260896008.md`, `notes/BUILD-43268206745.md`.
- Latest staged `boot-v4-nopac.img`/`boot-v4-ios27.img` checks are in those
  notes; no verified userland yet.

## Hard rules

1. **No personal name in any file, commit, or output.** Use `<user>` in docs and
   `%USERPROFILE%` in Windows commands.
2. **The agent never runs fastboot.** All fastboot commands are executed by the
   owner. The agent stages images and prints commands only. `adb` is allowed.
3. Storage budget 30 GiB. `/tmp` is a 3.8 GiB tmpfs; delete videos/frames after
   use (`/home` has plenty).
4. GitHub account `obaosp`; all repos public; macOS Actions free for public.
5. Apple artifacts (kernelcache, IPSW members, seeds) never go into a repo.

## Repositories

| Repo | Purpose | Head |
| --- | --- | --- |
| `github.com/obaosp/UniXNU-cupid` | device repo | `a91e0ba` |
| `github.com/obaosp/UniXNU-sm8450-common` | SM8450 SoC layer | `156e460` |
| `github.com/obaosp/uefi-cupid` | fork of uefi-sheng, `sheng` branch | `2629889` |

Workspace layout: `upstream/` reference clones, `port/` the two repos above,
`build/unixnu-ios` scratch UniXNU checkout, `notes/` supporting notes.

## Build pipeline (what works)

Device repo `.github/workflows/macos.yml`, macOS 26 arm64:

1. checkout device, `UniXNU/UniXNU` (main, `b6de3eb`), `obaosp/uefi-cupid`
   (default `sheng`) + firmware submodules.
2. Repair stale gitlink: `drivers/ArmCpu` pinned to `2e11cda` no longer exists;
   workflow sets `93a5030c5d983d0ef90f0fca93879d6e36ad1ba8`.
3. Apply `patches/unixnu/*.patch`.
4. `scripts/install-os-profile.sh` copies `profiles/os/ios-27.0.1-24A446`.
5. DTB first (`scripts/build-cupid-dtb.sh`, `clang -E`, dtc, fdtoverlay,
   waipio-v2 + cupid overlay, root identity patched; sha `7604f605`).
6. kernel + prelink (~10–17 min), package, firmware, then DarwinBoot submodule
   patch, payload, boot image. Total 17–23 min per run.
7. Artifacts: `cupid-bootimg` (`boot.img`, `payload.img`).

Patches carried by the device repo:

| Patch | Purpose |
| --- | --- |
| `patches/unixnu/0001-…nm-headers` | skip non-hex `llvm-nm` header lines (payload crashed on `int('Symbols')`) |
| `patches/unixnu/0002-…find-fat-in-initrd` | scan initrd for FAT (512-byte walk + `CUPIDESP` label fallback) |
| `patches/darwinboot/0001-…log-window-failure` | DEBUG the `NO WINDOW`/`FREE` run sizes; applied inside the submodule after the kernel step |

## OS profile (iOS 27)

`profiles/os/ios-27.0.1-24A446` (vendored; UniXNU main ships only iPadOS):
iPhone17,2 / D94AP, IPSW `iPhone17,2_27.0.1_24A446`, kernelcache sha
`fa07057b…` (`xnu-13432.2.10~2`), AMFI early init **`0xfffffff00921000c`**,
the iPhone prelink roots (iPad roots minus `IOHIDEventDriver`), and
`--fileset-reference` + `--allow-missing`. The fixture is the retargeted
upstream 24A446 set described above. 4 KiB stage 1, arm64e (`FEAT_PAuth`).

The iOS 26.5.2 (23F84) profile, config, fixture and one-off workflows were removed on 2026-11-12; iOS 27 is the only profile.

## Measured cupid facts (device, 2026-11-07)

- `soc_id=457`, revision 2.2 → **waipio v2**; `dtb_idx=10`.
- 8 cores; `paca pacg` on every core (FEAT_PAuth present).
- **Gunyah** at EL2 (`/sys/hypervisor/type=gunyah`, api 1, variant 81);
  kernel cmdline `kvm-arm.mode=protected`, `CONFIG_ARM64_PTR_AUTH=y`.
  Whether Gunyah traps `HCR_EL2.APK/API` is still untested.
- UFS `1d84000.ufshc` (mem), ICE `0x1d88000`/`0x1d90000`, PHY `0x1d87000`.
- userdata `sda38`: start512 `25362432`, size512 `466862040` →
  LBA `3170304..61528058` at 4096 bytes.
- `/proc/iomem` high banks: `0x800000000+0x39700000`,
  `0x839D00000+0x1E00000`, `0x840000000+0x140000000` (reserved tail from
  `0x96EF68000`).
- Live FDT `3d669081…` (773371 bytes, model “Cupid…”), pulled via MT Manager to
  `Download/cupid-fdt/fdt`; `/sys/firmware/fdt` is SELinux-blocked.
- Stock `uefi.img` is an **ELF64**: `PT_LOAD` vaddr `0xA7000000`, memsz
  `0x2A0000`, entry `0xA7000000`; `uefi` partition `0x2A2000`.
- Stock boot image header v4; `msm_drm.dsi_display0=…l3_42_02_0a_dsc_cmd`.
- Serial `1cb22738`, cpuid `0x0000043252a25a21`. PixelOS + KernelSU root; adb
  reachable from WSL via `/mnt/c/platform-tools/adb.exe`.

## Board/config decisions

- `board.os_profile = ios-27.0.1-24A446`
- components: ArmDTPlatform, ArmCpu, XnuPrelink, DarwinBoot
- kernel args: `-v serial=3 debug=0x14e kt_fixed_zones=120 -no_slto_panic
  use_contiguous_hint=0`
- `[userdata] 3170304..61528058`, `lba_bytes 4096`
- `[adt.defaults.u32] vmm-present=1`, `sleep-disabled=1`
- `[payload.adt] chip_id=457`, `dram_size=0x80000000`,
  `owned_memory_size` **currently `0x80000000`** (was `0x12e000000`)
- `[payload] size_mib=176`, volume `CUPIDESP`, panic_screen true
- uefi-cupid `Resources/Configs/cupid.toml`: FD base `0xA7000000`, size
  `0x2A2000`, **header_version 4**, pagesize 4096
- cupidPkg: `WaipioPkg`, `CUPID_VENDOR_HW=0`, SimpleFbDxe, console slowed to
  250000 µs/line, `PcdDebugPrintErrorLevel=0x80000000` (errors only)
- MemoryMapLib: ingress map + high DRAM Conv banks (`0x800000000`,
  `0x839D00000`, `0x840000000+0x12EF68000`), tail reserved.

## Device boot history (all via owner-run `fastboot boot`)

1. **v0 header** (`65cfa2fb…`): `fastboot boot` OKAY, black screen, stayed in
   fastboot. Cause: v0 `kernel_addr=0x8000`; v4 needed.
2. **v4 repack** (`72814ad9…`): UEFI ran — Project Silicium logo, UniXNU menu.
   Payload missing: `failed to locate SimpleFileSystem 964E5B22-…`.
   Cause: initrd `0x8C373000` size `0xBC8BE00` = LZ4 vendor ramdisk prefix
   (13,155,840) + our 176 MiB payload; 512-byte scan missed the FAT.
3. **v4 with label scan** (`cd7507f4…`): payload found, menu lists **iOS 27**;
   selecting it returns **“Out of resources”**. DarwinBoot `AllocateWindow`
   cannot find one conventional run of the requested 4.69 GiB window.
   Menu input (power/volume) does nothing: no `ConIn` driver.
4. **Current attempt** (run `42408717308`, device `a21ef96`, firmware
   `2629889`, high DRAM + `owned_memory_size=0x80000000` + DarwinBoot console
   logs): **build succeeded 21m38s**, DarwinBoot patch step passed.
   `boot.img` 186040320 bytes, sha256
   `541dea281f8ff06287b6e2dafd57dcb18e88f6c68e3ed34b06874cdfec1b8346`,
   staged as `boot-v4-win2g.img`. Owner boot pending. See
   `notes/BUILD-42408717308.md`.

5. **v4 + 2 GiB window** (`541dea28…`, firmware `2629889`): DarwinBoot
   allocated the window, loaded kernel + ADT, and **XNU started**. It panicked
   on the PAC key write: `Undefined kernel instruction pc=0xfffffff00ad881c0
   instr=d5` (MSR APIAKey). Gunyah sets `HCR_EL2.APK`.
   Device series patch `patches/xnu/pac-skip-trapped-keys.patch` disables the
   key-programming block; build `42411246238` tests whether `PACIA`/`AUTIA`
   also trap (`HCR_EL2.API`). Details: `notes/pac-trap-2026-11-07.md`.

6. **PAC-skip experiment** (run `42411246238`, device `b615029`): build
   succeeded; `boot.img` 186040320 bytes, sha256
   `158ff172d232fb3322a6f49b19df0ec1daba1e69629d4a56e8486f9660cc56c0`,
   staged `boot-v4-nopac.img`. Owner boot pending. If the next panic is a
   `0xdac1…` PACIA, Gunyah sets `HCR_EL2.API` too.

7. **PAC-skip result** (`158ff172…`, device `b615029`): identical panic at
   the same `pc=0xfffffff00ad881c0`, `instr=d5…` (renderer truncates the line).
   Removing the key `MSR`s did not move the PC, so the trap is almost certainly
   a **PAC instruction** (`pacibsp`/`pacia`, hint-space `0xd5…`), i.e.
   `HCR_EL2.API` is set as well as `APK`. Build `945761b` uploads
   `cupid-kernel-diag` (nearest symbol + objdump at the PC) to confirm.

8. **Diagnostic correction (important).** Artifact `cupid-kernel-diag` from run
   `42418002110` disassembled the wrong build; a follow-up against the exact
   panicking kernel (run `42411246238`, run11 payload) maps
   `0xfffffff00ad881c0` into `__TEXT_EXEC` at file offset `0x3d841c0`, word
   `0xeb13011f` = `cmp x8, x19` in `_wfe_timeout_configure + 0x40`. That is a
   valid instruction, so the reported PC is not an undefined PAC instruction.
   The panic line wraps: `instr=d5` + `1be228` = **`0xd51be228`** =
   `msr CNTP_CTL_EL0, x8`. The trap is the **physical timer**, not PAC.
   `_enable_virtual_timer()` writes CNTP_CTL "as a precaution"; Gunyah clears
   `CNTHCTL_EL2.EL1PCEN`, so it traps. Fix:
   `patches/xnu/timers-avoid-trapped-physical-timer.patch` (device series).
   PAC is NOT proven to trap. Kernel had reached timer setup.

9. **Timer-fix image** (run `42420741099`, device `30abf8a`): green 19m35s,
   `boot.img` 186040320 bytes, sha256
   `e6b5c17f4bed616a4da08d3b761c6e39514aa9d7383e6c069f102c9cfebf669d`,
   staged `boot-v4-timer.img`, destination hash verified; both timer and
   PAC-skip patches applied. Owner boot pending.

10. **Unmapped-call diagnosis (definitive).** The timer-fix image booted into
    the fileset and panicked in `unixnu_fileset_unmapped` from
    `0xfffffff00ab15578`. Parsing the emitted MH_FILESET shows that address is
    in `com.apple.kec.corecrypto/__TEXT_EXEC`; the `bl` at `0xab15574` calls the
    corecrypto import stub at `0xab15720`, whose GOT slot is
    `0xfffffff0083e31c8`. Decoded the slot in the exact pinned original
    kernelcache (`/tmp/kernelcache.decompressed`, sha256
    `fa07057b…`, fetched with the IPSW range reader): target
    `0xfffffff00ad05978` = **`__memcpy_chk`** in `com.apple.kernel`, identified
    by its panic string at `0xfffffff00706061c`. `fipspost_post_integrity`
    calls `__memcpy_chk(dst, src, len, dstlen)`.
11. The native kernel **does** define and export `__memcpy_chk` (and the other
    eight `*_chk` wrappers) in `osfmk/device/subrs.c` / `config/Libkern.exports`,
    but the matcher left the original wrappers unpaired. Fix carried as a
    reviewed-function fixture:
    `patches/xnuprelink/fileset-cupid-24A446-symbols.json`, pinned to this
    kernelcache sha256 and `com.apple.kernel`, with raw-byte sha256 evidence for
    all nine wrappers (`0xad05978`…`0xad05ddc`). The macOS workflow installs it
    into `UniXNU/kits/XnuPrelink/fixtures` after `./unixnu fetch`, before the
    kernel build. Hashes verified with the kit's own `Image`/`Side` code.

12. **Fixture verified in the next build** (run `42471867225`, device `673be3b`):
    green 19m56s; `boot.img` 186040320 bytes, sha256
    `9f19908b7214765ec53284391b8d0a85ec75b94c2bcd81ffd32e6110972d1574`,
    staged `boot-v4-chk.img` (destination hash verified). Prelink reports
    `stubbed_targets 169`, `missing_targets 17`, but corecrypto's panic slot
    changed: emitted GOT slot `0xfffffff0083e31c8` now targets
    `0xfffffff00ad3f568`, which disassembles to the native `___memcpy_chk`
    (`bti c; cmp x3,x2; b.lo panic; tail-call memcpy`). Run12's slot targeted
    the stub. The fix works.
13. Corecrypto still has **2 stubbed imports**, slots `0x83e3270/0x83e3278`.
    In the pinned original kernelcache those target
    `pmap_claim_reserved_ppl_page` (`0xb416214`) and
    `pmap_free_reserved_ppl_page` (`0xb41624c`), identified by their
    `"%s: function not supported in this environment @%s:%d"` panic wrappers.
    The original bodies panic on unsupported PPL; our native bodies return
    NULL/no-op, so the matcher correctly refused to pair them. Corecrypto
    probably never executes these slots (on a real iPhone they would panic),
    so do not add reviewed anchors unless a panic proves a call.

14. **Second fileset panic (boot of `boot-v4-chk.img`).** `from
    0xfffffff00b8d8f74`, `x0 0xfffffff8e5208bbc`, `x1 0`; frames are the
    `OSKext::start`/`OSKext::load` chain. `0xb8d8f74` is in
    `com.apple.driver.AppleM2ScalerCSCDriver/__DATA` (its BSS), so the
    return address is a stale x30, not the call site. The kext is AppleM2
    and the crash is in its start path. AppleM2 has four stubbed imports;
    the most likely is `0xfffffff00ab86b04` = `bti c; mrs x0,
    S3_4_C15_C10_6; ret` = `ml_get_hwclock` (the no-argument
    CNTVCTSS_EL0 read; the garbage x0 matches an argument-less callee).
    `boot-v4-chk.img` therefore reached kext start, not another timer/PAC
    fault.

15. **Fix in build `42476042673` (device `d1467b7`).** Added
    `0xfffffff00ab86b04 -> _ml_get_hwclock` to the reviewed fixture. The
    native `ml_get_hwclock` returns the same virtual timebase with
    `isb + CNTVCT_EL0`, so it is semantically equivalent and does not
    depend on Gunyah implementing the Apple `CNTVCTSS` alias. If the
    anchor applies, AppleM2's stubbed count drops from 4 to 3 and the boot
    should get past this point. If the panic repeats, the next step is to
    instrument the stub to print x8/x16/x17/x30, because the stale x30
    hides the GOT slot.

16. **Register-capture stub (build `42476379516`, device `f032cc0`).**
    Because the AppleM2 panic prints a stale x30, the device series now also
    carries `patches/xnu/fileset-report-registers.patch`: a naked
    `unixnu_fileset_unmapped` saves x0/x1/x8/x16/x17/x30 and calls
    `unixnu_fileset_unmapped_report`, which prints the raw and stripped x30
    plus those registers. The next panic therefore names the import stub:
    x17 is the GOT slot for a PLT `braa`, x8 is the slot for a shim `braa`.
    `tools/diagnose-unmapped-call.py --slot ADDR` then decodes the original
    callee and its strings in one command.

17. **Build `42476379516` (device `f032cc0`) green, 17m21s.** AppleM2 stubbed
    count is now **3** (was 4), reviewed functions **10**, stubbed targets 162.
    The emitted AppleM2 GOT slot `0xfffffff0080b55f8` now targets
    `0xfffffff00ad87e48`, which disassembles to `bti c; isb; mrs x0,
    cntvct_el0; ret` = the native `ml_get_hwclock`. Image 186040320 bytes,
    sha256 `db91b4b9709e59def7384368c570945146d7478fc286e4005ab1f07326d0151e`,
    staged as `boot-v4-regs.img`. The agent first put it in `Downloads` rather
    than `Downloads/cupid-unixnu`; re-copied and verified there. Owner boot
    pending. The stub now prints raw/stripped x30 and x8/x16/x17, so the next
    panic names the GOT slot (x17 for a PLT `braa`, x8 for a shim `braa`).

18. **Third fileset panic (boot of `boot-v4-regs.img`).** `from raw
    0xfffffff00b8d8f74 stripped 0xfffffff00b8d8f74`, `x0
    0xfffffff8a2074bbc x1 0`, `x8 0xb954c4b34e1d00db`, `x16 0x8e…`,
    `x17 0xfffffff008074a20`. The raw and stripped x30 are identical, so the
    strip is not the problem: the caller really has a stale x30 in AppleM2's
    `__DATA`. `x17` names AppleImage4 `__DATA_CONST`, not a stub slot; it is a
    leftover. The real call is via one of AppleM2's three remaining GOT slots,
    all of which resolve to the real naked stub `0xfffffff00ab6ae84` (the
    report function is the old address `0xfffffff00b405c60`).
19. `x0`/`x1` are non-canonical/garbage and the target-2 call sites set valid
    x0/x1/w2, while the target-4 call sites pass a timestamp/object. The
    AppleM2 start path calls target 3 `0xfffffff00ad714b8` from
    `0xfffffff0090a8af0` with no arguments. Target 3 reads two runtime-set
    globals at `0x7deb768/0x7deb770` (zero in the output), calls them with
    `x0=[0xb822f30]`, `x1=thread`, `x2=4`, `x3=&value`, and returns
    `value & 0x7fffffff`. It is the likely missing import.
20. **No native equivalent is known yet.** The 12377 source may genuinely lack
    the 13432 function. Run `42479847694` uploads `cupid-native-symbols` (the
    unstripped native kernel, the RELEASE-LTO reference and `kernel.json`) so
    the three AppleM2 targets can be matched offline rather than guessed.

21. **Native-symbol search (`42481732673` artifacts).** The 12377 native
    kernel (24,380,720 B), the RELEASE-LTO reference (15,871,680 B) and
    `kernel.map.json` are in `/tmp/cupid-syms2`. A relocation-masked shape
    search (`/tmp/match-target.py`, 55% threshold) found **no** native
    equivalent for `0xad714b8` or `0xb0de1d8`. This confirms they are 13432
    additions, not matcher failures. `0xac2534c` is the exception: its 16-byte
    body is `bti/cbz/ldr x0,[x0,#0x4e8]/ret`, and the native
    `_get_thread_ro_unchecked` is `bti/ldr x0,[x0,#0x4e8]/ret` — the same
    native thread field. The globals used by `0xad714b8` at
    `0x7deb768/0x7deb770` are overwritten by the native `__DATA_CONST`
    placement (`_bootstrap_pagetables`), so the original reader cannot be
    retained.
22. **Build `42483419767` (device `f2cf15d`)** binds both AppleM2 leftovers:
    `0xad714b8 -> _unixnu_apple_m2_clock_state` (device shim returning state
    0; caller uses `% 5` as a state index) and
    `0xac2534c -> _get_thread_ro_unchecked` (semantic match). AppleM2 stubbed
    should drop 3 -> 1. Target 2 (`0xb0de1d8`, 132 B: bzero + string hash +
    copy) remains unbound and will be diagnosed if it panics next.

23. **Image `boot-v4-m2b.img` staged** from `42483419767`: 186040320 bytes,
    sha256 `a5363a33f41af2de446ba788c3fddb0a885ed9427e75b0559cd1a5b59b74f7f9`,
    destination `cmp` identical. Emitted slot checks: `0x80b5630` ->
    `0xab6aea4` (`bti c; mov w0,#0; ret`, shim) and `0x80b5698` ->
    `0xabfd750` (`bti c; ldr x0,[x0,#0x4e8]; ret`,
    `_get_thread_ro_unchecked`). Owner boot pending.

24. **Fourth fileset panic (boot of `boot-v4-m2b.img`).** Same stale x30
    `0xfffffff00b8d8f74`, x0/x1 garbage. The run17 emitted slots show
    `0x80b5630 -> 0xab6aea4` (clock shim) and `0x80b5698 -> 0xabfd750`
    (thread-ro getter) are resolved; only `0x80b5620` still targets the stub
    `0xab6ae84`. So the panic is AppleM2 target 2
    (`0xfffffff00b0de1d8`), the last stubbed import.
25. **Target 2 is a 13432 property helper**: 132 bytes, zeroes the caller
    buffer (x1, size w2), looks up a string by the key in x0, copies
    object+0x55c. The relocation-masked search found no 12377 equivalent.
    The known call site at `0x90f5240` ignores the return. Build
    `42487922088` (device `d2015f7`) adds `_unixnu_apple_m2_property`: zero a
    valid buffer, return NULL (absent property). The panic showed x1=0, so
    the shim checks for NULL. Expected AppleM2 stubbed 1 -> 0.

26. **Build `42487922088` (device `d2015f7`) green, 18m42s.** Stubbed
    targets 151, missing 17, reviewed 13, and AppleM2 no longer appears:
    all three slots resolved — `0x80b5620` -> `0xab6aeb0` (property shim),
    `0x80b5630` -> `0xab6aea4` (clock shim), `0x80b5698` -> `0xabfd788`
    (thread-ro getter). `boot.img` 186040320 bytes, sha256
    `e27eefbacf18d19206abe2a94cdcf24b19636e66fd80f68869b54f9253c5c863`,
    staged `boot-v4-m2c.img` (destination `cmp` identical). Owner boot pending.
    The background watcher did not resume; the image was fetched and staged
    directly.

27. **Fifth fileset panic (boot of `boot-v4-m2c.img`).** Same stale x30
    `0xfffffff00b8d8f74`, x0/x1 garbage, x17 AppleImage4 data. I verified the
    boot image's FAT ramdisk contains the run18 payload kernel
    (sha256 `b2c82ae5…`, `cmp` identical to the artifact), and run18's three
    AppleM2 slots are resolved, so this is a **different kext's** stubbed slot,
    not AppleM2 target 2. AppleImage4 has six stubbed targets, including
    `0xb0de25c` (the function immediately after target 2) and `0xb11a998`
    (shared with Image4); a post-AppleM2 kext is the likely caller.
28. **Build `42491207244` (device `5fbf764`)** extends the naked stub to save
    x0..x30 and prints up to four saved registers that point into kext
    `__DATA_CONST`/`__DATA`. The slot is loaded into an arbitrary register, so
    x16/x17 alone were leftovers. Boot the staged `boot-v4-reggs.img`; the
    candidate slot list names the actual import in one step.

29. **Diagnostic image `boot-v4-reggs.img` staged** from `42491207244`
    (device `5fbf764`): 186040320 bytes, sha256
    `7fe9e25a9ba8cd9b7bd6ac3c82347509b2e480c30bbc1c14616cec34be4efffe`,
    destination hash verified. Emitted stub
    `0xfffffff00ab6ae84` saves x0..x30 (sub sp,#0x100; stp pairs; str x30) and
    calls the report at `0xab6aed8`, which prints four candidate data-range
    registers. Boot it; the panic adds `slots <p> <p> <p> <p>`.

30. **Register/stack probe result (boot of `boot-v4-reggs.img`).** The panic
    now prints `slots 0xfffffff008074a20 0xfffffff00b8e330 0xfffffff00b8e330
    0xfffffff00b70598`. None is one of the 151 stubbed slots; the actual slot
    register was overwritten by the loaded target. The only kext-data candidate
    is AppleImage4 `__DATA_CONST` (`0x8074a20`), which points at data, not the
    stub. The stubbed slots are all in `0x7f0…0x83e…`. The caller is therefore
    not AppleM2 (all its slots resolved) and is most likely **AppleImage4**,
    which has six stubbed imports.
31. **Build `42500873109` (device `32ded61`)** binds AppleImage4's six targets
    (`0xabde90c`, `0xabdea40`, `0xb0de25c`, `0xb0fca08`, `0xb11a998`,
    `0xb4182c8`) to diagnostic probes that panic with the target address, and
    extends the report to save the caller stack pointer and print up to six
    data-range candidates from registers and the caller stack. The next panic
    names the target directly (or gives its slot from the stack).

32. **AppleImage4 target pre-analysis** (for the probe build): `0xabde90c`
    and `0xabdea40` are atomic lock/owner routines (`casa` on `[x1]`,
    `tpidr_el1`, magic `0x37ab6fbbf7ab6fbb`); `0xb0de25c` is a string getter
    (returns `object+0x55c` or `object+0x56d`) and is the companion of the
    already-shimmed property helper; `0xb0fca08` is a virtual dispatch through
    `[x3+0x28]`; `0xb11a998` touches `0x7e35000` globals atomically; and
    `0xb4182c8` is a 16-byte tail wrapper to `0xb4182d8`. The shape search
    found only weak/no matches in 12377. The probe boot picks the one that is
    actually called.

33. **Build `42500873109` (device `32ded61`) green, 16m05s.** Reviewed 19;
    stubbed 146 (was 151). The six AppleImage4 probes applied (AppleImage4
    stubbed 6 -> 3), but the three remaining stubs are different targets:
    `0xabde640`, `0xabdeb5c`, `0xabdeb78` (slots `0x8074eb8`, `0x8074ec8`,
    `0x8074ed0`). Binding can expose newly unmatched neighbours, so the
    stack/register scan is the robust identifier. `boot.img` 186040320 bytes,
    sha256 `01cd85036018e2782613731f982392a8b3cdd752576b5cd48ba200430b96ad67`,
    staged `boot-v4-probe.img` (destination hash verified).
34. **Subagent watcher fixed**: the background `gh run watch` ended the
    subagent's turn without reporting. Future monitoring uses one foreground
    bounded loop and must not return until the copy/verify prints. The
    corrective test run completed and printed the staged hash.

35. **Probe result: `unixnu probe: AppleImage4 0xfffffff00b11a998`.** The
    target is the one-time security-flag initializer: it reads a runtime struct
    at `0x7e35330` and flag byte `0x7e35350`, caches status 2 at `0x7e3520c`
    and a flag word at `0x7e35210`, and writes them to out-pointers x0/x1.
    The 12377 native `__DATA_CONST` placement overwrote those globals.
36. **Build `42527192447` attempt 2 (device `8ac8d5c`) green.** Attempt 1
    failed on a transient XNU source-fetch timeout; the rerun succeeded.
    stubbed 146, missing 17, reviewed 19, AppleImage4 3/0, Image4 4/0. All
    three `0xb11a998` slots (`0x8074e20`, `0x80c8060`, `0x83ae858`) now
    target `0xab6b038`, the shim `bti/cbz x0/mov w8,#2/str/cbz
    x1/str wzr/ret`. `boot.img` 186040320 bytes, sha256
    `af1d0f1386ee8dc2e90f2b4187b3f9c44120335580823e9cab01779d3a68aad5`,
    staged `boot-v4-image4.img` (destination hash verified).

37. **Panic after the flags shim**: raw/stripped x30 was **code**
    `0xfffffff008fe3250` (AppleImage4), x17/slot `0xfffffff008074eb8`, whose
    original target is `0xabde640`. The XnuPrelink map from run 42481732673
    had **already paired the full `lck_mtx_gate` family**
    (`init/alloc_init/open/handoff/steal/wait`) to native symbols; the probe
    and fixture changes had made the current matcher leave them unmatched.
38. **Build `42580343675` (device `8c237cc`) green.** All six `lck_mtx_gate`
    bodies are now reviewed-bound by raw-byte hash to the native
    `_lck_mtx_gate_*` symbols. stubbed 143, missing 17, reviewed 25;
    **AppleImage4 0 stubbed**. Slot `0x8074eb8` targets `0xab91910`, the exact
    native `alloc_init` body (kalloc + initialize). `boot.img` 186040320
    bytes, sha256 `55e0f69c8c6f7f1e00e497948577afc9a549e92ae1c718ff5e5df3f160d197ac`,
    staged `boot-v4-gate.img` (destination hash verified).

39. **Next probe: `unixnu probe: AppleImage4 0xfffffff00abdea40`.** The two
    remaining AppleImage4 probes are the 13432 gate lock/unlock bodies
    (`0xabde90c`, `0xabdea40`): `casa` owner/state with magic
    `0x37ab6fbbf7ab6fbb` on the original gate struct, no native pair. The rest
    of `lck_mtx_gate` is bound to the native implementation.
40. **Build `42650614774` (device `e8240e6`) green.** Both lock/unlock
    originals are bound to `_unixnu_apple_image4_gate_noop`; slots
    `0x8074ed8`/`0x8074ec0` target `0xab6b054` (`bti c; ret`). stubbed 143,
    missing 17, reviewed 25; AppleImage4 absent. `boot.img` 186040320 bytes,
    sha256 `a1e3fbd5445f11a456ee6115eca6c779ab5d43b44c33654539d4e8874e3c9edf`,
    staged `boot-v4-gate2.img` (destination hash verified). The no-op is a
    bring-up workaround for early single-threaded start; port the real
    owner/state logic if contention appears.

41. **Panic in sandbox**: raw/stripped x30 = sandbox code `0xa907544`,
    x17 = sandbox `__DATA_CONST` slot `0x83c2458`, original target
    `0xac991f8`. The target is a 36-byte alignment-mask getter:
    `bti; cbz x0; ldrb w8,[x0,#0x2c]; else w8=14; lsl w8,#-1; mvn w0,w8;
    ret` -> `(1<<shift)-1`. The native `__DATA_CONST` placement overwrote the
    kalloc_type view at `0x7e87c58`.
42. **Build `42660728511` (device `8337ebd`) green.** Bound `0xac991f8` to
    `_unixnu_sandbox_kalloc_mask`, returning the original fallback `0x3fff`.
    Sandbox 19 stubbed / 1 missing; slot `0x83c2458` targets `0xab6b05c`
    (`bti c; mov w0,#0x3fff; ret`). stubbed 141, missing 17, reviewed 26.
    `boot.img` 186040320 bytes, sha256
    `160a3d757cbdb74bbe327f0833cc96e3550c6054dce015cb328787eef3399375`,
    staged `boot-v4-sandbox.img` (destination hash verified). The remaining 19
    sandbox stubs are not in the map; the next panic should name its slot.

43. **Next sandbox panic**: raw/stripped x30 `0xa87b4a4`, x17
    `0xfffffff0083c2578`, original target `0xac48238`. The target validates an
    index against original pmap/VM tables at `0x7de5e30/0x7de5e90/0x7debdd0`
    and only panics on mismatch; the native placement overwrote those tables.
44. **Build `42666472489` (device `8ff1377`) green.** Bound `0xac48238` to
    `_unixnu_check_noop`; slot `0x83c2578` targets `0xab6b068` (`bti c;
    ret`). Sandbox report count still 19/1 (binding exposed another unmatched
    neighbour), stubbed 141, missing 17, reviewed 27. `boot.img` 186040320
    bytes, sha256
    `38acdf6d5bd524ebbf0c4536d1db6b94f1fb1676df5560a59e0e6282e0c9c202`,
    staged `boot-v4-sandbox2.img` (destination hash verified). No-op check is a
    bring-up workaround.

45. **Next sandbox panic (boot of `boot-v4-sandbox2.img`)**: raw/stripped
    x30 `0xa8fcf30`, x17 `0xfffffff0083c2550`, original target `0xac48180`.
    The XnuPrelink map pairs this exact body to native **`_zalloc_ro`**: it
    computes a zalloc_ro zone entry at `0xb747f80 + index*0xc0`, allocates,
    validates the result against the original pmap tables, and panics on
    mismatch. Build `2ddec24` binds it by raw-byte hash to `_zalloc_ro`
    (stubbed 140 expected, reviewed 28).
46. **GitHub Actions partial outage.** Runs `42671244945` (push) and
    `42671791124` (workflow_dispatch) both completed `failure` with **zero
    jobs**; the workflow file is byte-identical to the last successful run
    (`8ff1377`). `githubstatus.com` reports `Actions: partial_outage`. The fix
    is committed but no new image exists yet; `boot-v4-sandbox2.img` is the
    last built image and still panics at `0xac48180`. Retry the build when
    Actions recovers.

47. **Repos marked work in progress** (2026-11-09): `obaosp/UniXNU-cupid`
    and `obaosp/UniXNU-sm8450-common` have a README warning, a WIP description,
    blank issues disabled with a contact link, and a pinned+locked notice
    (cupid #3, common #1). `obaosp/uefi-cupid` has the README warning on its
    default `sheng` branch, a WIP description, and issues already disabled.
    Commits: cupid `9b49a44`, common `51de11d`, uefi `6f66fb3`.

48. **Actions recovered; build `42673995744` (push, device `5d49ec8`) green,
    17m33s.** It includes the `_zalloc_ro` binding (`eb33b5b` in rewritten
    history): reviewed 28, stubbed 139 (was 141), missing 17, sandbox 18/1.
    Slot `0x83c2550` targets `0xabf0638`, the native `_zalloc_ro` body
    (`0xb702ac0 + index*0x100`, call `0xabef514`). `boot.img` 186040320 bytes,
    sha256 `678d30412738e7a97a5abe0ab44892b07d34a5e78b41ef2a0151df2da609ebc1`,
    staged `boot-v4-sandbox3.img` (destination `cmp` identical). The redundant
    dispatch `42677755864` was cancelled.

49. **Panic in AppleARMPlatform**: raw/stripped x30 `0x85f6ca0`, x17
    `0x7f0c1b8`, original target `0xad46814`. The target scans original
    `__DATA_CONST` entries at `0x7e1125c/0x7e11278` and returns an index or -1;
    the native placement overwrote the table. The caller at `0x85f6ca0` tests
    bit 31 and takes its missing-platform-data path.
50. **Build `42679598563` (device `ae3c3bf`) green**: reviewed 29, stubbed 137
    (was 139), missing 17, AppleARMPlatform 11/2 (was 12/2), sandbox 18/1.
    Slot `0x7f0c1b8` targets `0xab6b070` (`bti c; mov w0,#-1; ret`). `boot.img`
    186040320 bytes, sha256
    `971853ebc7dc02b99b16b5199d48db189da89e3205161623a18384d99415ac97`,
    staged `boot-v4-armplat.img` (destination hash verified).

51. **iOS 27 → iOS 26 pivot (2026-11-09).** The 24A446 kernel does not match
    the public 12377 source, which forced 30 reviewed shims, the PAC-skip patch
    and the report-registers probe. The iPhone17,2 26.5.2 kernelcache is
    xnu-12377.122.8~1, the same major/minor as 12377.121.6, so the profile now
    uses only the boot-progress OS patch and must prelink natively.
    - profile `ios-26.5.2-23F84`; kernelcache sha `2276364d…`; AMFI wrapper
      `0xfffffff008edda30` (the 24A446 `+0xe7ec` lands mid-function here).
    - device XNU series is only `timers-avoid-trapped-physical-timer.patch`;
      `pac-skip-trapped-keys.patch`, `fileset-report-registers.patch` and
      `fileset-cupid-24A446-symbols.json` were deleted.
    - defconfig `cupid_ios26_defconfig`; workflow artifacts `cupid-ios26-*`.
    - local resolver check: `status --json` selects `ios-26.5.2-23F84`, the
      2276364d kernelcache, AMFI 0xfffffff008edda30 and the timer patch.
52. **Root images still pending.** iPhone17,2 26.5.2 `OS` /
    `Cryptex1,SystemOS` APFS volume UUIDs and raw image sha256 need macOS
    `/usr/bin/aea` + `ipsw fw aea --key`. The kernel bring-up does not read
    them; fill `[root]` and `[payload.adt] root_match_volume_uuid` before the
    storage/root milestone.

53. **First iOS 26 build `42688310664` (device `39b14e6`) failed at prelink**,
    not at the source match: `Native __DATA_CONST overlaps a retained segment`.
    The native `__DATA_CONST` is `0x11c000`; AppleARMPlatform's retained
    `__DATA_CONST` is at `+0x119f40` from the root mapping, so the native
    constants + `__LASTDATA_CONST` (0x4000) do not fit. The `_corecrypto_kext_start`
    link message is the normal bootstrap pass (also present in green 24A446
    builds). Notes: `notes/BUILD-FAIL-42688310664.md`.
54. **Root identities obtained** (run `42688639330`, commit `29dc688`):
    OS `094-54688-107.dmg` 9,430,892,544 bytes sha256 `14b119c0…`, volume
    `1A2E284A-0A7E-40A9-8F5D-35A1C1F44E9E`;
    Cryptex1,SystemOS `094-54806-109.dmg` 5,244,977,152 bytes sha256
    `7e992fd0…`, volume `21AAD942-A60B-4026-B7B4-0A57205CC9A9`. Both are now
    in the profile `[root]` and `root_match_volume_uuid`; tooling is
    `tools/ios26-roots.py` + `.github/workflows/ios26-roots.yml`.
55. **Layout fix `8c0685b`**: `patches/xnu/disable-dtrace.patch` drops the
    `__sdt`/`__sdt_cstring` sections (0x14701) and `LOCK_STATS` (which needs
    DTrace), enough for the native `__DATA_CONST` + marker to fit before
    AppleARMPlatform. Build `42692475344` failed on `LOCK_STATS needs dtrace`;
    the patch now disables both. DTrace is not needed for bring-up.

56. **Build `42692475344` (device `8c0685b`) failed in the bootstrap compile**:
    `lock_group.h:102: invalid configuration: LOCK_STATS needs dtrace`.
    `CONFIG_DTRACE` was disabled but `LOCK_STATS` was not. `disable-dtrace.patch`
    now comments out both `options CONFIG_DTRACE` and `options LOCK_STATS`
    (commit `60a9cef`); build `42693850887` is running. Note:
    `notes/BUILD-42692475344.md`.

57. **Build `42693850887` (device `60a9cef`) failed at `LDFILELIST bsd`** in the
    bootstrap pass. `CONFIG_DTRACE` off removed the DTrace sources but the bsd
    partial link still referenced the subsystem, and the full
    `kernel-bootstrap.log` was not uploaded because `Collect text logs` ran
    outside `UniXNU`. The DTrace path is abandoned: `disable-mach-assert.patch`
    now comments out `MACH_ASSERT` (the 0x2ef3c `__assert` section; 7199
    `assert()` calls vs 90 `release_assert`) and keeps DTrace/LOCK_STATS. The
    workflow now uploads `logs/*.log` and `kernel/*.json` even on failure.
    Note: `notes/BUILD-42693850887.md`.

58. **Build `42695556743` (device `54856ca`) failed in `genassym`**:
    `ipc_port.h:204` requires `sizeof(struct ipc_port) == 160`; with
    `MACH_ASSERT` off it evaluated to `144`. The prelinked iPhone kexts expect
    the 160-byte layout, so `MACH_ASSERT` cannot be disabled.
    `patches/xnu/no-assert-strings.patch` now keeps `MACH_ASSERT` and only
    no-ops `assert`/`assertf`/`assert3s/u/p`; the struct fields stay and the
    7,199 assert message blocks leave `__DATA_CONST,__assert` (the 90
    `release_assert` entries remain). The workflow now uploads full
    `logs/*.log` and `kernel/*.json` on failure. Note:
    `notes/BUILD-42695556743.md`.

59. **Build `42697177601` (device `1d6222f`) reached prelink**: the
    `no-assert-strings` patch fixed the layout (8692/21033 functions). Without a
    fileset reference the matcher left **1668 targets / 18367 sites** (apfs
    3757, AppleM2 2706, AppleARMPlatform 1755, ApplePMGR 1443, IOGPUFamily
    1427), `mapping_complete false`. A local rerun with the 12377 RELEASE-LTO
    reference dropped the same pair to **93 targets / 769 sites**. The pivot
    removed the reference unnecessarily: `build-fileset-release-reference.py
    --tree . --lto` is back in the board archives and the profile passes
    `--fileset-reference`; no `--allow-missing` yet. Note:
    `notes/BUILD-FAIL-42697177601.md`.

60. **Reviewed fixture for iPhone 26.5.2 + `--allow-missing`.** The exact
    reference left 92 owner-site pairs / 766 sites. `fileset-cupid-23F84-symbols.json`
    binds six functions by string/call evidence:
    `0xae84f1c`→`_ml_set_interrupts_enabled_with_debug` (string),
    `0xa737fd8`→`_zfree` (calls `zfree_ext`, 0.83 shape),
    `0xabb4bc8`→`_uiomove64` (thunk), `0xa738be0`→`_zalloc_ro` (calls
    `zone_id_require_ro_panic`), `0xa712330`→`_task_deallocate` (calls
    `task_deallocate_internal`), `0xab9ed00`→`_vnode_getwithref` (calls
    `vnode_getwithref_noblock`). Local exact-native/reference run:
    **stubbed 76 targets / 448 sites, missing 4 / 4, reviewed 6, candidate
    written.** `--allow-missing` is now in the profile. The stub reports the
    next unmatched call.

61. **First iOS 26 boot image green (run `42703598609`, device `8e51b0d`).**
    6 reviewed anchors; `--allow-missing` used; **stubbed 76 targets / 448
    sites**, missing 4 targets / 4 sites. `kernel.macho` 85,819,392 bytes
    sha256 `525ac5e5…`. `boot.img` **186,040,320 bytes**, sha256
    **`07531c5d2877458392944c78e8cb30b18db8fb0085b5f93e528298643875f722`**,
    v4 header, gzip kernel 2,760,896 bytes, Shim `text_offset 0xa7000000`,
    `ARMd` at 0x38, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    size/sha256/`cmp` verified. Note: `notes/BUILD-42703598609.md`.
62. **Improved iOS 26 boot image green (run `42703962893`, device `0553985`).**
    8 reviewed anchors; `--allow-missing` used; **stubbed 72 targets / 252
    sites**, missing 4 targets / 4 sites. `boot.img` **186,040,320 bytes**,
    sha256
    **`c5b9f6203ce1b715d42eba6bfb7df781c0029a8e4f5da55e003d94b7bbf31ab0`**,
    v4 header, gzip kernel 2,760,896 bytes, Shim `text_offset 0xa7000000`,
    `ARMd` at 0x38, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    size/sha256/`cmp` verified. Note: `notes/BUILD-42703962893.md`. This is the
    image to boot.

63. **First iOS 26 XNU start (2026-11-10).** The owner booted
    `boot-v4-ios26.img` (sha256 `c5b9f620…`) and got
    `fileset: original component called an unmapped kernel function from
    0xfffffff008d05be8`. The call site resolves to
    `com.apple.security.AppleImage4` calling original `0xfffffff00abda26c`, the
    one-time security-flag initializer whose globals
    `0x7cd6ee8/0x7cd6eec/0x7cd6ef0` the native placement overwrites. Reused the
    24A446 shim `_unixnu_apple_image4_flags` (status 2, flags 0) via
    `patches/xnu/image4-flags-shim.patch`; the fixture now has nine reviewed
    bindings. Note: `notes/PANIC-2026-11-10-ios26-image4.md`. Rebuild and boot
    the next image.

64. **Build `42779052201` (device `95f9925`) failed at resolve/fetch**:
    UniXNU main pins `drivers/AppleKeyStoreState` at `6ff4f11…`, which is no
    longer reachable from the remote (`main` is `58e5461e…`). The workflow now
    repairs both stale gitlinks (ArmCpu and AppleKeyStoreState) before fetch.
    A local clone of UniXNU main confirmed AppleKeyStoreState is the only stale
    pin; all other submodule pins fetched. Rebuild with the nine-binding
    fixture and `image4-flags-shim.patch`.

65. **Build `42779635883` (device `18515b3`) green** with the repaired
    AppleKeyStoreState pin and nine reviewed bindings: **stubbed 70 targets /
    248 sites**, missing 4, 9 anchors. `boot.img` **186,040,320 bytes**, sha256
    **`06faab1b66d5b19c3039adbc36bfad109b03ea6b7da2c4a79159d8fd9837c181`**,
    v4, Shim `text_offset 0xa7000000`, `ARMd`, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    verified. Note: `notes/BUILD-42779635883.md`. This is the image to boot.

66. **Second iOS 26 boot panic (2026-11-10), image `06faab1b…`.** The stub
    reported `from 0xfffffff0080309b8`, but that address is stale data (the
    caller reached the stub through a tail branch); the backtrace includes
    AppleImage4 `0x8d05eac` and the `x0` argument is a gate pointer
    (`0xfffffff7a5d0f40`). The iOS 27 report-registers probe was removed at the
    pivot, so the slot is not in the panic.
    **Batch fix instead of another single-target boot:** the fixture now binds
    16 functions, adding the `lck_mtx_gate` open/steal/alloc/destroy family,
    `pmap_free_reserved_ppl_page`, `pmap_claim_reserved_ppl_page` and another
    `ml_set_interrupts_enabled_with_debug`. `fileset-register-report.patch`
    replaces the simple stub with a register-saving report (x0-x30, x16/x17,
    data-slot candidates). Rebuild once; any remaining stub names its slot.

67. **Build `42868427376` (device `fc35996`) green** with 16 reviewed bindings
    and the register-saving stub: **stubbed 69 targets / 324 sites**, missing 4.
    The extra anchors reclassified callers, so sites rose from 248 while targets
    fell from 70. AppleImage4 stubs dropped 8→4. `boot.img` **186,044,416
    bytes**, sha256
    **`7ad0ae5fc1c9e13f11c73c3a17975cf3fcd1f615faaf978938f818bd9f7c5fd1`**,
    v4, Shim `text_offset 0xa7000000`, `ARMd`, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    verified. Note: `notes/BUILD-42868427376.md`. The stub now prints x16/x17
    and the data-slot candidates, so the next panic names the target.

68. **Third iOS 26 boot panic (2026-11-10): native gate-type check, not a
    fileset stub.** The batch bound original `0xa6d3360` to
    `_lck_mtx_gate_destroy`, but `0xa6d2f60` allocates with
    `_lck_mtx_gate_alloc_init`; the native destroy panicked with
    "Trying to destroy a gate that was allocated by gate_alloc_init; gate_free
    should be used instead". Corrected the deallocator to
    `_lck_mtx_gate_free`; the register report is still in the image for the
    next true stub. Rebuild once.

69. **Build `42874377686` (device `3136965`) green** with the corrected
    `_lck_mtx_gate_free` pairing (same 16 anchors, 69 targets / 324 sites,
    missing 4). `boot.img` **186,044,416 bytes**, sha256
    **`e404641fb96d9cbeea359aed03dca7f534bc2bf07d808def88af65b628724e03`**,
    v4, Shim `text_offset 0xa7000000`, `ARMd`, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    verified. The register report is still the stub; a true fileset panic will
    print x16/x17 and the slot candidates. Note: `notes/BUILD-42874377686.md`.

70. **Fourth iOS 26 boot panic (2026-11-10): the register report fired, but
    the stub was reached through a tail branch from native kernel code.**
    Raw/stripped x30 `0xfffffff00a4b9b60` is in `apfs`, x0 `0x2000000000000000`,
    x1/x8 `0xfffffff00a5d0f40`; x16/x17 are zero and the data-slot list is
    unhelpful. This is the same 69-target cluster, not a new single target.
    **Stop booting.** `tools/ios26-kext-imports.py` + `ios26-kexts.yml` decrypt
    the OS/SystemOS images, mount them and dump the owning kexts' undefined
    symbols/binds; map every stubbed address to its symbol name and bind the
    cluster in one fixture. No device boot until that batch is ready.

71. **Kext import extraction is unavailable.** The only standalone kext in
    the OS image is `IOHIDFamily.kext`, and it has no `Contents/MacOS` binary;
    the SystemOS cryptex has no `.kext` bundles. The kext code exists only in
    the kernelcache, so there is no import-name table to extract. Batch the
    apfs roots instead: bind apfs `0xa880b58` to `_vnode_getwithref` (calls
    `vnode_getiocount`; the panic's x1/x8 vnode `0xa5d0f40`) and
    `0xa8c8d40` to `_zfree` (calls `zfree_ext`). The remaining stubs stay
    `--allow-missing`; the register report names the next family.

72. **Build `42899582423` (device `2ddaf9b`) green** with the apfs-root batch:
    18 anchors, **stubbed 66 targets / 310 sites**, missing 4. apfs stubs
    dropped 7→5. `boot.img` **186,044,416 bytes**, sha256
    **`844c9b6c2b24dcd8c6a305bfad66b649c6fdcfe6506d6ddbdb37e748eb223b02`**,
    v4, Shim `text_offset 0xa7000000`, `ARMd`, ramdisk 184,549,376. Staged
    `%USERPROFILE%\Downloads\cupid-unixnu\boot-v4-ios26.img`; destination
    verified. Note: `notes/BUILD-42899582423.md`.

## Immediate next step

1. Boot the staged iOS 27 image `boot-v4-ios27.img` (sha `25795301…`,
   build `43268206745`) and send the panic screenshot. Do not overwrite
   `boot-v4-ios26.img`; it is the fallback.
2. If the panic names one of the 8 metaclass slots, `_gIODTPHandleKey`,
   `_audio_active`, `_tk_rawcc`, `_tk_nin` or `_gPESerialBaud`, retarget that
   data entry from the reference data map / kext GOT consumer and rebuild.
3. If the panic is a true kext import stub, bind its family
   (`stubbed_targets`: MFI 11, IOSurface 7, IOGPU 6, sandbox 6, ARMPlatform 5,
   apfs 5, Image4 5, IOHID 4, PMGR 2, CoreAnalytics 2).
4. If userland fails on 4 KiB user maps or 16 KiB dyld fixups, port the generic
   sheng `T0SZ_USER`/pmap, `vm_dyld_pager` 16 KiB and stack-shift hunks listed
   in `notes/IOS27-SHENG.md`.
5. Roots: decrypt the iPhone 27 `OS` / `Cryptex1,SystemOS` images and fill
   `[root]` + `root_match_volume_uuid` when the kernel gets that far.

## After XNU starts (roadmap)

Storage (SM8450 UFS component in `package/Sm8450Ufs`, host-tested registers +
UFSHCI command path; needs kext transport, UCD/PRDT, READ(10), SMMU), display
(SimpleFbDxe works; XNU display needs SDE nodes and d94ap ABI), input (FTS over
SPI, no ConIn), GPU (no Adreno 730 component), network (WCN6750/6855 TBD),
audio (CS35L41/ADSP), power (PM8550/PMK8550).

## Environment gotchas

- `python3` 3.14; no gcc/clang locally; dtc + libfdt extracted under
  `/tmp/dtc-local` and `/tmp/fdt-lib`; pcpp installed for local DTS checks.
- `gh` lives at `~/.local/bin/gh`; export PATH in every shell.
- `/tmp` fills with 80 MB videos: copy, extract, then delete.
- `unixnu` resolver: `$HOME/projects/unixnu-cupid/build/unixnu-ios`,
  device via `-D ../../port/UniXNU-cupid`.
- Porting record checker: `python3 scripts/porting-record.py check --device
  ../../port/UniXNU-cupid`; every changed path needs its owning area’s findings
  or evidence updated or CI fails.
- macOS `cpp` breaks on `-x assembler-with-cpp`; use `clang -E`.
- `mkbootimg` v4 page size is fixed at 4096 (no page-size field); parse v4
  headers accordingly.
- `git apply` of DarwinBoot patches must run inside the submodule after fetch.

## Context protocol (compaction-proof)

- This file and `NEXT.md` are the authoritative memory. Read both first in any
  new or compacted session; update them before ending a turn that changes
  state (commits, hashes, run results, device results).
- Delegate routine context-heavy work to subagents and keep only their short
  reports: watching a build, downloading/verifying/staging artifacts, reading
  videos or long logs, repo audits, record-check fixes.
- Subagents must never run adb or fastboot, and must not print personal names.
- Build artifact staging subagent (session `ses_e485c202affeSo32gh7YO3vzIA`)
  is handling run `42408717308` -> `boot-v4-win2g.img`; it writes
  `notes/BUILD-42408717308.md`.
- If a subagent reports a new fact, fold it into this file immediately.

- **APFS stub sweep:** post-flash boots named three stubbed APFS callees:
  `_zfree` (0xac475f4), `_cluster_max_io_size` (0xad87160), and the outlined
  `decmpfs_cnode_free` body (0xadee60c). Fixture now has 156 reviewed
  anchors; prelink 33 stubbed/17 missing, APFS stubs 0. Build `43629694092`
  (`c0f1b02`) staged image sha256
  `5706f1fba9e597cec3328449dae95ba89e8137284afbf8e6223757a42ee9b6e2`.
  Next: boot; if the APFS data reference `0xb70c680` or the IOStorageFamily
  stub is reached, diagnose it with the same tool.

- **Root mounted, owner trust enabled:** post-flash boot 3 reached
  `rootvp not authenticated after mounting` — APFS mounted the OS root, but
  Apple's `FSIOC_KERNEL_ROOTAUTH` failed on the unsealed source root.
  `6698fc3` enables `XNU_OWNER_ROOT_AUDIT`/`TRUST` and makes
  `native_verified_block_root_authorized()` accept the unverified source
  root. Build `43632685798` staged image sha256
  `d75ff2c678a8ff074727f328089cdb4077b63015c7255ada565e1b6160cae743`.

- **Second `_zfree` copy bound:** post-owner-trust boot named AMFI/IOSurface's
  call to the kext-facing `_zfree` copy at `0xfffffff00abd0d50`. Fixture entry
  added (157 anchors; prelink 31 stubbed, was 33). Build `43635365713`
  (`5ec9ecb`) staged image sha256
  `08d3d5a06596347e9027f7e9b64ec19e7cec7b15715303641df61610174df514`.

- **proc_ppid bound:** post-owner-trust boot 2 (sandbox) named the stubbed
  `proc_ppid` at 0xfffffff00b0dd71c (AMFI shared). Fixture entry added;
  prelink 158 anchors, 29 stubbed. Build `43638174884` (`ba183a5`) staged
  image sha256
  `3a6151534fe44d589b5a77e7f9c3009707de53d66589f572f2f177ccdc48e7bc`.

- **launchd reached, code-signing bypass added:** userland starts launchd from
  the mounted root; the namespace then SIGKILLs it (namespace 9 code 0x8).
  Added `amfi_get_out_of_my_way=1 cs_enforcement_disable=1` to the boot args.
  Build `43641118375` (`d529aac`) staged image sha256
  `bbbbdc7b99e516ff069417a3145d1703ae33fa726091d5671c6f2683ec29329a`.
  Next: if launchd proceeds, the missing Data seed (`/private/var`) is the
  next likely blocker; the payload currently has no `--data-ramdisk`.

- **Android wiped for interim use:** owner ran `fastboot -w` to use the phone
  on Android; userdata is Android again. The verified iOS userdata image is
  safe on Linux and re-staged on Windows (sparse, sha256
  `ebd47808…`; raw sha256 `b6de4382…`). Flashing it again will wipe Android.
- **AMFI-only boot image:** build `43644084364` (`f77f2c5`) removed the
  rejected `cs_enforcement_disable=1`; args are now `amfi_get_out_of_my_way=1`
  only. Image sha256
  `a2f6c75bd8831de476fcb3a3f0c0724fb45628e47ab35705c813301ec99a485f`,
  staged. It has not been booted yet (phone on Android).
- **Space:** removed obsolete `ufsprobe`, `ufsread`, `ios27` boot images from
  the Windows staging folder (~534 MiB). Windows now holds only the current
  ufsroot and the verified sparse userdata; C: has ~1.8 GiB free. Linux keeps
  the raw+sparse images on the 922 GiB-free disk.

- **StaticTrustCache added:** launchd's exec was denied with
  OS_REASON_EXEC / code 0x8 (EXEC_EXIT_REASON_SECURITY_POLICY), stack
  load_init_program -> __mac_execve -> process_signature. The payload now
  includes the IPSW StaticTrustCache (91,753 bytes) via `--trust-cache`.
  Build `43699279461` (`6a4171c`) staged image sha256
  `5c965bc87b705ffc9a9f4fb0f2e4a3f314dc0153375fc8870a329ae09d778975`.
  Userdata remains flashed; boot the new image to test launchd.

- **Trust bundle (not raw IM4P):** the raw StaticTrustCache made the UniXNU
  loader return "Compromised Data": DarwinBoot's ValidTrustCaches expects a
  two-module bundle. The workflow now extracts StaticTrustCache +
  Cryptex1,SystemTrustCache IM4P payloads and builds
  `build/cupid-trust.bundle` (94,884 bytes, sha256 51cbff77…), passed with
  `--trust-cache`. Build `43701967306` (`5b1f982`) staged image sha256
  `1ba77354af6ede9cf127aec0361b827afffda6be0bb8b089f46f13883fe724df`.
  Userdata remains flashed; boot the new image.

- **APFS `apfs_smr` stale reference (2026-11-15):** `smr_enter` faulted on
  `x19 = 0xfffffff00b70c680`, the original kernelcache's `__vfs_smr`, because
  APFS's pre-bound `__got` slot (`0x83d6a70`, second at `0x83cc150`) was not
  translated to the native `__vfs_smr` (`0xb6c1a40`). The prelink `missing`
  report already listed `com.apple.filesystems.apfs: 0xb70c680 x2`. Added a
  reviewed data anchor `0xb70c680 -> __vfs_smr` to the cupid 24A446 fixture;
  a local prelink with the augmented map rebinds both GOT slots to
  `0xb6c1a40`. Rebuild `boot-v4-ios27-ufsroot.img` and boot with the current
  userdata.

- **Build `43708801594` (`be63570`) succeeded:** the APFS `apfs_smr` anchor is
  in the payload; both GOT slots now rebase to the native `__vfs_smr`
  (`0xb6c1a40`) and APFS is gone from `missing`. New image
  `boot-v4-ios27-ufsroot.img`, 186,044,416 bytes, sha256
  `734b0154f2e1248b4d752941dc82956e3be58869632ae276165ad13f43ab6645`, staged
  on Windows. Userdata remains flashed; boot it.

- **AppleImage4 gate no-op fixed (2026-11-15):** the diagnostic run showed the
  gate panic from AppleImage4's sysctl path. Its gate try-close/close imports
  were still bound to `_unixnu_apple_image4_gate_noop`, leaving the gate open
  (`data=1`). The fixture now binds the two original bodies
  (`0xabde90c`, `0xabdea40`) to `_lck_mtx_gate_try_close` and
  `_lck_mtx_gate_close`; local prelink confirms the GOT slots now point at
  `0xab8971c`/`0xab89778`. Build `43720201502` (`ab8d7e9`) pending/staged.
