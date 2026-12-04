# NEXT — active queue

iOS 27 is the only target; the iOS 26 profile/config/fixture/workflows are removed.

## Current build: AppleImage4 gate wrappers (43720201502)

The diagnostic run (`43714906773`) named the gate owner: AppleImage4
(`com.apple.security.AppleImage4`) in a sysctl path. Its gate try-close and
close imports were still bound to `_unixnu_apple_image4_gate_noop`, so the gate
stayed open (`data=1`) and `lck_mtx_gate_wait` panicked.

Fixture fix: bind original `0xfffffff00abde90c` to `_lck_mtx_gate_try_close`
and `0xfffffff00abdea40` to `_lck_mtx_gate_close`. Local prelink verification:

```
0xfffffff008074ec0 -> _lck_mtx_gate_close      (0xab89778)
0xfffffff008074ed8 -> _lck_mtx_gate_try_close  (0xab8971c)
0xfffffff008074ee0 -> _lck_mtx_gate_wait       (0xab898e4)
```

Build `43720201502` (`ab8d7e9`) is building; the image still has the
diagnostic sysctl/gate-caller prints. Boot it when staged and report the next
panic if any. Remaining risk: the other 16 unresolved kext data references.

## Hardware sequence

1. Boot `boot-v4-ios27-ufsroot.img`. Without the flashed image the UFS driver
   still reads GPT/LBA 3170304 and then reports no valid SHNGROOT manifest;
   that is the expected first result and proves the runtime ran.
2. Flash `build/userdata-root.img` (owner-run `fastboot flash userdata`).
   This writes the iOS 27 OS/SystemOS windows over the phone's Android
   `/data`; ~15.13 GiB. Image sha256
   `b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`.
3. Boot the same image again. Expect the windows to publish and the APFS OS
   volume `E3F4AED0-4454-4D5B-833C-E27E99C4F67B` to mount (SystemOS
   `8B599D21-9ABD-4050-8BA2-C61349890BED`).
4. Then continue the userland milestone in `notes/IOS27-SHENG.md` (4 KiB/T0SZ/
   dyld, launchd, display/input).

## Immediate risks to check on the next failure

- The archive plan requires `component:ShengUfs` and `component:RamBlock`
  (the runtime compiles `drivers/RamBlock/NativeRamBlock.cpp` from the tree);
  do not add `CONFIG_XNU_EXTRA_LD_ARCHIVES` (the UFS archive is force-loaded
  already).
- `SourceStorage.cpp` compiles as C++ against the kernel; the Boot* sources
  compile as C. A missing header is likely a package file not copied yet.
- The runtime panics if `IOStorageFamily` or APFS fails to load; those are
  prelinked in the target kernelcache.
