# iOS 27 — what the sheng port does, and our retarget

Date: 2026-11-12. Sources: `UniXNU/UniXNU-sheng` (`cd73e23`),
`UniXNU/XnuPrelink` (`440589b`), `https://unixnu.com/...` (4 KiB page tables,
arm64e profiles, prelink, security, bring-up).

## The sheng recipe

sheng boots iPadOS 27.0.1 (24A446) with:

- `patches/xnu-12377/zzzz-sheng-ipados27-bringup.patch` plus the board series
  (`zzye-sheng-cpu-idle`, `zzyf-sheng-amp`, `zzyd-sheng-audio-addon-mount`,
  `source-storage-runtime`, `vmwait-dyld-pager-source-release`, and the
  AppSync/Wi-Fi/Bluetooth/latency patches).
- XnuPrelink’s upstream **`fixtures/fileset-24A446-symbols.json`**:
  **156 functions, 29 data, 1 site** with native (not `_unixnu_*` shim)
  destinations. This is the piece our first iPhone 27 attempt lacked; we had a
  30-shim fixture instead.
- `build-fileset-release-reference.py --tree . --lto` and the board’s 27
  prelink roots (the profile roots plus the USB stacks, with
  `!AppleOnboardSerial`/`!AppleSMC`).
- `early_security_init` = the original AMFI initializer.

## Our iPhone 27 retarget

iPad fixture input hash `38e6d9fa…`; iPhone 17,2 24A446 hash `fa07057b…`.

- **Functions:** 36 exact byte-hash matches and 93 shape matches (most 1.00,
  because the kernel functions are the same code at different addresses) =
  **129 retargeted**; merged with the old iPhone 27 shims that still have C
  implementations → **140 reviewed functions**.
- **Data:** the **13 `vnop_*_desc`** entries retargeted by the unique
  `vnop_*` name string and the `vdesc_name` slot (iPhone bases
  `0xfffffff00b70cf…`–`0xfffffff00b70d7…`). The 8 metaclass slots
  (`OSObject`, `OSCollection`, `IOMemoryDescriptor`, `IOUserClient`, `IOCPU`,
  `IOService`, `OSString`, `OSArray`) and `_gIODTPHandleKey`, `_audio_active`,
  `_tk_rawcc`, `_tk_nin`, `_gPESerialBaud` are **not yet retargeted**.
- **Local prelink** with the old iOS 27 native/reference: **62 stubbed
  targets / 62 sites**, **17 missing / 18 sites**, 140 anchors + 13 data.
  The CI build `43260896008` (before the 13 data) gave the same counts and
  staged `boot-v4-ios27.img` sha `4a93239e…`; iOS 26 fallback is
  `boot-v4-ios26.img` sha `844c9b6c…`.

The vnode descriptors were the sheng `vfs_fsadd+0x364` panic fix: `vfs_fsadd`
indexes the operation vector through `vdesc_offset`; an unresolved
`vnop_mknod` descriptor was read as zone data (offset `0xaaaaab`). Binding the
13 descriptors prevents that. The 8 metaclass slots need the reference data
map/source-consumer path (the iPad `gMetaClass` class-name field was not a
chained-fixup slot in the current scan; inspect the reference data map and the
kext GOT consumers next).

## Generic parts of the sheng 24A446 bring-up patch

Worth porting to any native 4 KiB arm64e target; the rest is sheng-specific.

Generic:
- `T0SZ_USER` / `TCR_EL1_KVA_ENTRY` / `pmap_pt_attr_4k_user` /
  `pmap_apply_user_tcr`: a 47-bit TTBR0 user range for arm64e userland
  (`osfmk/arm64/proc_reg.h`, `start.s`, `arm/pmap`, `arm_vm_init.c`,
  `mach/arm/vm_param.h`, `sleh.c`).
- `HAS_16BIT_ASID` + the `pmap_bootstrap` ID_AA64MMFR0 check; `cpu_data_init`
  guards `cpu_sw_asids` with `!HAS_16BIT_ASID`.
- 16 KiB fixup-page handling in `vm_dyld_pager.c`
  (`fixupPage64`/`fixupPageAuth64`/`fixupCachePageAuth64`, `dyld_pager_peek`,
  `mwli_page_size` > `PAGE_SIZE` assembly) for a 4 KiB kernel.
- `stack.c`: align the whole stack allocation (+3 guard pages) and export
  `unixnu_kernel_stack_shift`; the 24A446 fixture’s one **site** binds
  AppleMFI’s `PAGE_SHIFT_CONST` GOT slot to it.
- `wimg_to_pte`: `is_dram_addr(pa) || pa_valid(pa)` keeps DRAM outside the
  first gDramBase window Normal, not Device.
- `pmap_batch_set_cache_attributes_internal`: `pmap_sync_wimg` when a page
  leaves write-back.
- `pexpert/gen/bootargs.c`: weak `PE_builtin_boot_args` so the board can
  embed defaults under the 1023-byte command-line limit.
- `cpu_start`: `flush_dcache` of `ResetHandlerData`, `const_boot_args`,
  `cpu_ttep` for non-Apple secondary cores.
- `sleh_irq` / `sleh.c` user-fault mask uses `T0SZ_USER`.

Sheng-specific (do not copy blindly): AppSync/install trust, audio addons,
USB host/device probes, GPU/sandbox grant, Qcom/Sheng source storage, Edge
scheduler matrix, exception ring/logging, the latency traces, and the
`sheng_sigp_recover` idle policy (board/hypervisor behavior; evaluate on
cupid before porting).

## UniXNU docs that matter for iOS 27

- **arm64e** (`/porting/arm64e`): iOS/iPadOS 27 are arm64e only; the profile
  builds XNU with PAC and links the original arm64e kexts. Requirements: every
  CPU has FEAT_PAuth; EL1 can write all five key registers; PAC instructions
  do not trap; native 4 KiB stage 1; SoC support exists. Record each check.
- **4 KiB page tables** (`/xnu/four-k-page-tables`): BCM2837 is 4 KiB
  (TG0=0, TG1=2); use `PAGE_SIZE`/`ARM_PGBYTES`, keep the code-signing hash
  shift separate, set every user map to 4 KiB, align DMA to `PAGE_SIZE`, use
  4 KiB SMMU tables, decode PGZ before masking, use `ptoa()`/`phystokv()` for
  physical addresses above 4 GiB.
- **Prelink** (`/concepts/prelink`): native kernel + original kernelcache,
  roots closure, slide, `early_security_init` from an
  `AppleSecurityExtension`, sparse index, JSON report. The original component
  code stays unchanged; the native kernel supplies platform/CPU/storage.
- **Security** (`/concepts/security`): trust cache bundle and pins; 4 KiB
  code signing derives per-4 KiB hashes from the verified 16 KiB blocks
  (`XNU_NATIVE_CS_HASH_CACHE`); `amfi-only-platform-code` and the original
  AMFI initializer; owner-root/Audit patches; verified-root and storage
  integrity.
- **Bring-up** (`/porting/bring-up`): UEFI → UniXNU → payload → DarwinBoot →
  kernel entry → storage/root → userland, one stage at a time; keep the image
  and last log before changing inputs.
- The arm64e page names sheng as the only supported device and recommends the
  newest 27 profile; this is the pattern we are now following with the
  iPhone17,2 24A446 profile.

## Next actions

1. Boot the vnode-data iOS 27 image; if it panics on a metaclass data target,
   retarget the 8 slots from the reference data map/kext GOT consumers.
2. Retarget `_gIODTPHandleKey`, `_audio_active`, `_tk_rawcc`, `_tk_nin`,
   `_gPESerialBaud` by their named source consumers.
3. If userland fails on the 4 KiB user map or 16 KiB dyld fixups, port the
   generic `T0SZ_USER` and `vm_dyld_pager` hunks above, then the stack-shift
   site.
4. Keep the iOS 26.5.2 image as fallback until iOS 27 reaches a stable
   userland checkpoint.
