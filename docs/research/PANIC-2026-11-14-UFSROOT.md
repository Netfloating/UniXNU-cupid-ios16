# Panic 2026-11-14 — unaligned data abort in bzero (UFS root image)

Image: `boot-v4-ios27-ufsroot.img`, build `43589690669` (`61bd11e`),
sha256 `1c51b8b1…`. Booted with Android userdata still in place.

## Panic

```
Unaligned kernel data abort. at pc 0xfffffff00b451ce8, lr 0xfffffff00b3a4888
esr 0x96000061  far 0xfffffff26959c040
```

Decoded with the native kernel symbols from the same build:

- PC `0xfffffff00b451ce8` -> `___bzero + 0x48`, the `dc zva, x3`
  instruction (the prelinked `__TEXT_EXEC` maps back to native
  `0xfffffff007ba1ce8`).
- far `0xfffffff26959c040` is 64-byte aligned; `dc zva` faults because the
  memory is **non-cacheable**, not because the address is misaligned.
- Caller: `NativeUfs::hostBringUp + 0xfbc` -> `hostContiguous + 0x1b8` ->
  `bzero`. The write-combine request-list buffer (4096 bytes,
  `kIOMapWriteCombineCache`) comes back from
  `IOBufferMemoryDescriptor::getBytesNoCopy()` as non-cacheable memory, and
  `bzero`'s block path uses `dc zva`.

The stack was `kernel_bootstrap_thread -> bsd_init -> native_source_storage_start
-> NativeUfs::startRoot -> NativeUfs::hostBringUp -> hostContiguous -> bzero`.
The runtime did start; this is not the expected "root manifest rejected"
panic, because it fails during the request-list preparation before the
manifest read.

## Fix

`hostContiguous()` now zeroes through `zero32()` (the device-memory safe
32-bit store loop already used by the read test) instead of `bzero`, and
skips `dc civac` for the write-combine list mapping. `hostBringUp()`'s main
DMA zeroing also uses `zero32` before `cacheCivac`. This keeps the list
coherent without `dc zva`/`dc civac` on non-cacheable memory.

## Second boot (image 3c7a2335…): unaligned store in hostIssue

After the first fix the runtime reached the NOP OUT path and panicked again:

```
Unaligned kernel data abort. at pc 0xfffffff00b3a3554
esr 0x96000061  far 0xffffff760a34004
```

Decoded:

- PC -> `hostIssue + 0x160`, instruction `stur x9, [x12, #4]`.
- x12 is `slot.utrd`, which after `hostSlotsUpgrade` points into the
  **write-combine request-list page** (`0xffffff760a34000`).
- clang merged `words[1] = 0` and `words[2] = 0x0f` into one 8-byte store at
  offset **4** (and likewise `stp` pairs at 0xc/0x14). The list is
  non-cacheable device memory, so an unaligned 8-byte store is an alignment
  fault; 32-bit stores at 4-byte-aligned offsets are fine.

Fix: `hostIssue`'s UTRD dword view is `volatile uint32_t *`, so every dword
is a separate `str` at a naturally aligned offset; `hostClearUcd`'s UCD
zeroing is volatile too. The request-list page itself was already zeroed with
`zero32` in the previous fix.

## Third boot (image 5088a959…): expected manifest rejection

```
SourceStorage: UFS start failed (root step 3: root manifest rejected)
@SourceStorage.cpp:323
```

This is the expected result with Android userdata still installed: the
runtime adopted the controller, read LUN 0's GPT, found `userdata` at LBA
3170304, read its first block, and correctly rejected it because Android
ext4 has no `SHNGROOT` manifest. UFS transport, GPT parsing, userdata read
and the manifest parser all work.

Next: flash `build/userdata-root.img` (owner-run) and boot the same image
again. It is staged on the Windows side as
`%USERPROFILE%\Downloads\cupid-unixnu\userdata-root.img`
(sha256 `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`).

## Post-flash boot: APFS called the stubbed _zfree

After flashing `userdata-root.sparse.img` and booting the same image, the
runtime published the windows and APFS started; it then panicked:

```
fileset: original component called an unmapped kernel function
from raw 0xfffffff00aa4b7b0 stripped 0xfffffff00aa4b7b0
...
```

Decoded with `tools/diagnose-unmapped-call.py`, the prelinked
`kernel.macho`, and the pinned original kernelcache:

- caller: `com.apple.filesystems.apfs/__TEXT_EXEC`, call at `0xaa4b7ac`
- import stub `0xaa7da64` -> GOT slot `0xfffffff0083d6990`
- original callee: `0xfffffff00ac475f4`, an 80-byte function
- the body (`ldp x20,x21,[x0]; ldrh w22,[x20,#0x34]; bzero(x1,w22);
  tail branch to zfree_ext`) is instruction-for-instruction identical to
  native `_zfree` at `0xfffffff007330128`. The prelink map had paired
  `_zfree_ext`/`_zfree_percpu` but missed this local wrapper.

Fix: add a reviewed `functions` entry for `_zfree` to
`patches/xnuprelink/fileset-cupid-24A446-symbols.json`
(original size 80, sha256
`23128e7c8529c846918e9ae9f51452820bf7eb733f1ef18a81849f6145d68321`).
A local prelink with the updated fixture gives **154 reviewed anchors,
35 stubbed functions** (was 36), and the APFS GOT slot now resolves to the
native `_zfree` (`0xfffffff00abe0128` in the emitted image), not the
unmapped stub.

## Post-flash boot 2: APFS called the stubbed cluster_max_io_size

```
fileset: original component called an unmapped kernel function
from raw 0xfffffff00a9c77cc stripped 0xfffffff00a9c77cc
```

Decoded:

- caller: `com.apple.filesystems.apfs/__TEXT_EXEC`, call at `0xa9c77c8`
- import stub `0xaa7c154` -> GOT slot `0xfffffff0083d5d08`
- original callee: `0xfffffff00ad87160`, 120 bytes, `bti c; cmp w1,#2/1;`
  reads mount fields `+0x900..+0x90c`, clamps and returns a max I/O size
- this function sits immediately before original
  `_cluster_throttle_io_limit` (`0xad871d8`), exactly as native
  `_cluster_max_io_size` (`0xfffffff0074dc82c`) sits before native
  `_cluster_throttle_io_limit` (`0xfffffff0074dc900`). Source:
  `bsd/vfs/vfs_cluster.c`.

Fix: add the reviewed `_cluster_max_io_size` binding to
`fileset-cupid-24A446-symbols.json` (original size 120, sha256
`771b957e12b31f01c86f56241d7462e1800cdb50913f5b868bbc0e05c5894819`).
Local prelink: **155 reviewed anchors, 34 stubbed functions** (was 35);
the APFS slot now resolves to the native function
(`0xfffffff00ad8c82c` emitted).

Remaining APFS targets in the prelink report: stubbed `0xadee60c` and
missing data `0xb70c680`; diagnose them if the next boot reaches them.

## Pre-emptive third APFS stub: decmpfs_cnode_free

The prelink report still listed APFS stubbed `0xadee60c`. It is the 84-byte
outlined body of `decmpfs_cnode_free`: it loads the `decmpfs_cnode_zone`
global, zeros the cnode, and tail-calls `zfree_ext`. The map has no original
symbol for it (it jumps from `_decmpfs_cnode_alloc` to
`_decmpfs_cnode_init`); native `_decmpfs_cnode_free` is a thunk that loads the
same zone and tail-calls `_zfree`, which does the same zero+free.

Added the reviewed binding (`original_size` 84, sha256
`edd372c1874957b42e0e3929423ceebf60f4521c26f5f18d386357bf5409a085`).
Local prelink: **156 anchors, 33 stubbed** (was 34); APFS has no stubbed
targets left. The remaining APFS `missing` data reference is
`0xb70c680` (x2), diagnosed if the next boot reaches it.

## Post-flash boot 3: root mounted, Apple root auth failed

```
rootvp not authenticated after mounting @bsd_init.c:1109
Frames ffffffff00b3f4610 ffffffff00b342c8c ffffffff00b3c112c
       ffffffff00ad325d0
```

The APFS root mounted. The base XNU check then ran
`VNOP_IOCTL(rootvnode, FSIOC_KERNEL_ROOTAUTH)` and the original APFS kext
returned an error because the source root is not an Apple-sealed root.

Fix for the bring-up: enable the sheng owner-root trust path and make its
query accept the source root by construction:

- `CONFIG_XNU_OWNER_ROOT_AUDIT=y`
- `CONFIG_XNU_OWNER_ROOT_TRUST=y` (the arch
  `offline-owner-root-binding-audit.patch` then accepts the root when
  `native_verified_block_root_authorized(device)` agrees)
- `SourceRootBinding.cpp` forces `NATIVE_VERIFIED_BLOCK=0` and returns 1
  from `native_verified_block_root_authorized()` for the unverified
  bring-up. Its other queries remain strict.

The owner check also requires the root mount to be `MNT_RDONLY` and to have
a device vnode; APFS mounts the iOS root read-only, so this should hold. If
the same panic returns, the next step is to print `autherr`/`readonly` from
the checkpoint globals.

## Post-owner-trust boot: the second _zfree copy

```
fileset: original component called an unmapped kernel function
from raw 0xfffffff00b0d2104
```

The caller is `com.apple.kernel` through GOT slot
`0xfffffff0080c8278`; the original callee is `0xfffffff00abd0d50`, an 80-byte
function with the same body as `_zfree` (load the zone/object, bzero the
requested bytes, tail `zfree_ext`). It is the **kext-facing second copy** of
`_zfree`; AMFI and IOSurface both call it.

Fix: add a reviewed fixture entry for this copy (size 80, sha256
`8ec1eecfe1d351fd1282d894352b3657363bb72352c7a5b4fdc5b9cf1b2e7b68`) with
`native_symbol = _zfree`. Local prelink: **157 anchors, 31 stubbed** (was
33; two sites for the same original target), and the slot now resolves to
native `_zfree` (`0xfffffff00abe0128` emitted).

## Sandbox called the stubbed proc_ppid

```
fileset: original component called an unmapped kernel function
from raw 0xfffffff00a8f38cc
```

Decoded:

- caller: `com.apple.security.sandbox/__TEXT_EXEC`, call at `0xa8f38c8`
- import stub `0xa9082d4` -> GOT slot `0xfffffff0083c2248`
- original callee: `0xfffffff00b0dd71c`, 120 bytes, between
  `_proc_checkdeadrefs` and `_proc_original_ppid`
- this is the source position and body of `proc_ppid`; native
  `_proc_ppid` is `0xfffffff0077c0ff4`. AMFI shares the same target.

Fix: add the reviewed `_proc_ppid` binding (size 120, sha256
`1464e4dd2a79f82931b0f0c2e6d234cf464dcbde62e587c76d48b5d82772dfcc`).
Local prelink: **158 anchors, 29 stubbed** (was 31; sandbox+AMFI share the
target), and the slot now resolves to native `_proc_ppid`.

## Userland: launchd killed by the namespace

```
unexpected SIGKILL of launchd with reason -- namespace 9 code 0x8
description none
```

The root mounted, owner trust passed, and **launchd started**; the kernel's
SIGKILL tracer then panicked because the namespace killed launchd. This is
the unsealed/unverified root: the base XNU code-signing path still enforces
the root/AMFI policy after the owner-trust bypass.

Bring-up fix: add the documented code-signing bypass boot arguments
`amfi_get_out_of_my_way=1` and `cs_enforcement_disable=1` to the kernel
arguments. XNU's `kern_codesigning.c` reads both and treats signatures as
platform binaries / disables enforcement. This is bring-up-only; the final
configuration must use the owner-signed root policies.

## AMFI rejects cs_enforcement_disable

```
"can't has cs_enforcement_disable"
@AppleMobileFileIntegrity.cpp:5710
```

The release AppleMobileFileIntegrity kext rejects `cs_enforcement_disable=1`
outright. Remove it and keep only the documented `amfi_get_out_of_my_way=1`
(the developer bypass XNU's `kern_codesigning.c` also honors). If AMFI
rejects that too, the bypass has to move into the prelinked AMFI binary or
the XNU codesigning path.

## launchd exec security policy

The AMFI-only image still killed launchd, with the same panic:

```
unexpected SIGKILL of launchd
reason -- namespace 9 code 0x8 description none
```

Decoded from the native stack:

- `namespace 9` = `OS_REASON_EXEC`
- `code 0x8` = `EXEC_EXIT_REASON_SECURITY_POLICY`
- stack: `load_init_program -> __mac_execve -> process_signature ->
  psignal_internal -> panic`

So launchd's **exec** was denied by the MAC/AMFI signature policy
(`machine_task_process_signature`), not by a generic sandbox kill.
`amfi_get_out_of_my_way=1` alone did not bypass this release AMFI policy.

Fix: add the IPSW's **StaticTrustCache** (the OS trust cache that carries
launchd's CDHash) to the payload. The macOS workflow now extracts
`Firmware/043-69909-664.dmg.aea.trustcache` (`unixnu ipsw fetch
StaticTrustCache`) and passes it as `--trust-cache` to `unixnu build
payload`; the payload writes `kernel.macho.trustcache` and the ADT
`TrustCache` handoff. The boot image carries it; userdata is unchanged.

## "Compromised Data" from the single trust cache

The trust-cache image did not reach XNU at all: the UniXNU menu reported
`'ios 27' returned: Compromised Data`. The DarwinBoot loader requires a
**bundle** of version-2 trust modules (`ValidTrustCaches`: u32 count, u32
offsets, each module at a 4-byte-aligned offset, version 2, exact
24 + entries*24 length, ascending CDHashes). We passed the raw IM4P
`.trustcache` file, so the loader read the DER header as a module count and
refused it.

Fix: extract both IPSW IM4P trust caches, take their IM4P payloads, and build
the two-module bundle the loader expects:

```
bundle = struct.pack('<3I', 2, 12, 12 + len(static)) + static + system
```

- static payload: 91,728 bytes, 3,821 entries, sha256 `8aa7c5ea…`
- system payload: 3,144 bytes, 130 entries, sha256 `9ded10b5…`
- bundle: 94,884 bytes, sha256 `51cbff77…`, accepted by the DarwinBoot
  `ValidTrustCaches` check locally.

The macOS workflow extracts
`StaticTrustCache` + `Cryptex1,SystemTrustCache`, builds
`build/cupid-trust.bundle`, and passes it to `build payload --trust-cache`;
the boot image then carries a loader-acceptable trust-cache handoff for
XNU/AMFI.

## APFS smr_enter: stale `apfs_smr` (2026-11-15)

The post-trust-cache image reached XNU and panicked at
`smr_enter+0x28` (`pc 0xfffffff00aba8368`, `esr 0x96000045`, `far 0x0`) with
`x19 = x21 = 0xfffffff00b70c680`.  This is **not** a bad SMR initializer: the
address is the **original kernelcache's** `__vfs_smr` struct (its `smr_name`
`"VFS"` sits at `+0x28`), which is zero in the native fileset layout, so
`smr->smr_pcpu` reads as NULL.

The caller is the APFS kext: `apfs_smr` is the kernel export alias
`_apfs_smr:__vfs_smr` (`config/Private.exports`, `bsd/sys/vnode.h`), and APFS
calls the exported `smr_enter` through its shim island at `0xaa7ccf4`
(`__got` slot `0x83d62d8` -> `smr_enter`).  The argument comes from APFS
`__got` slot `0x83d6a70`, a pre-bound chained rebase that still targeted
`0xfffffff00b70c680` (the original VFS SMR) instead of the native
`0xfffffff00b6c1a40`.

The prelink report already named the two sites:
`missing: com.apple.filesystems.apfs: {0xfffffff00b70c680: 2}`.  `__vfs_smr`
was not in the reviewed data anchors, so the fileset emitter could not
translate the kext's data reference (function references were translated
normally).

Fix: a reviewed data anchor in
`port/UniXNU-cupid/patches/xnuprelink/fileset-cupid-24A446-symbols.json`:

```
original      0xfffffff00b70c680   (original __vfs_smr)
native_symbol __vfs_smr
addend        0
```

A local prelink of the pinned native kernel (`7e6f16af…`) and original
kernelcache (`fa07057b…`) with the augmented map moves both APFS GOT slots
(`0x83d6a70`, `0x83cc150`) to `0xfffffff00b6c1a40` and removes the APFS
`missing` entry.  The VFS SMR startup entries already target `0xb6c1a40`, so
the native struct is initialized once the kext points at it.

The same report still lists 16 other unresolved kext data references (owners
`AppleARMPlatform`, `AppleARMWatchdogTimer`, `ApplePMGR`, `IOAVFamily`,
`IOHDCPFamily`, `IOHIDFamily`, `IOReportFamily`, `IOStorageFamily`,
`IOSurface`, `sandbox`) at original addresses such as `0xb794680`,
`0xb792640`, `0x7e5a880`, `0x7e87df8`; they are the next candidates if a
follow-up boot faults on a stale data pointer.

The local A/B prelink (same pinned inputs and emitter, only the augmented map
differs) changes **exactly 6 bytes**: the three low bytes of each of the two
APFS GOT slots (`0x13c8150` and `0x13d2a70` in the file), turning the chain
target offset `0x4708680` into `0x46bda40` (i.e. `0xb70c680` ->
`0xb6c1a40`).  "Unresolved closure references" drops from 15 to 13, exactly
the two APFS sites.  No other byte of the 91,373,568-byte candidate changes.

## AppleImage4 gate no-op (2026-11-15, diagnostic run 43714906773)

The diagnostic image printed every sysctl root/OID and extended the gate panic.
The next panic named the owner:

```
Trying to wait on a not closed gate 0xfffffff2bdb74c00
current_thread 0xfffffff570dbd630 data 1 flags 70001 ts 0x0
caller 0xfffffff00ab8934c 0xfffffff00ab89bc4 0xfffffff008fdf0e8 0xfffffff00b08e0bc
```

- `data = 1` is `GATE_ILOCK` with no holder: the gate was left open.
- The caller chain is `gate_wait` -> `lck_mtx_gate_wait` -> AppleImage4
  (`0x008fdf0e8`, `com.apple.security.AppleImage4` `__TEXT_EXEC+0xa3c8`) ->
  `sysctl_root` -> `_sysctl`.
- AppleImage4 first calls `lck_mtx_lock`, then a **gate try-close**, then
  `lck_mtx_gate_wait` if the try-close fails.

The try-close and blocking-close imports were still bound to the fixture's
bring-up no-op:

```
0xfffffff008074ec0 -> _unixnu_apple_image4_gate_noop
0xfffffff008074ed8 -> _unixnu_apple_image4_gate_noop
```

The two original bodies are at `0xfffffff00abde90c` (returns a status; CASes
`gt_data` from 0 to `tpidr_el1` after checking `gt_flags & 0x60000` and the
`0x37ab6fbbf7ab6fbb` magic) and `0xfffffff00abdea40` (the same CAS, blocking,
void return). They match the native `lck_mtx_gate_try_close` /
`lck_mtx_gate_close` wrappers, which take the same `(lock, gate)` ABI and call
`gate_try_close`/`gate_close` with the same magic. The no-op mapping left the
gate open, so the wait immediately panicked.

Fix: rebind the two fixture anchors:

```
0xfffffff00abde90c -> _lck_mtx_gate_try_close
0xfffffff00abdea40 -> _lck_mtx_gate_close
```

Local prelink verification with the pinned native/reference kernels:

```
0xfffffff008074ec0 -> 0xfffffff00ab89778  _lck_mtx_gate_close
0xfffffff008074ed8 -> 0xfffffff00ab8971c  _lck_mtx_gate_try_close
0xfffffff008074ee0 -> 0xfffffff00ab898e4  _lck_mtx_gate_wait
```

The other AppleImage4 gate slots already pointed at
`lck_mtx_gate_open`/`steal`/`lock`/`unlock`. Build `43720201502` (`ab8d7e9`)
carries the fix; the diagnostic sysctl prints remain for the next boot.
