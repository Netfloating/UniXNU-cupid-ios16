# Boot milestone — kernel reaches launchd (exec returns 0)

Date: 2026-11-22. Device: `cupid` (Xiaomi 12, SM8450), iPhone17,2 iOS 27.0.1
24A446 arm64e. Kernel: UniXNU `82b847c` + the cupid fixture.

## Result

`/sbin/launchd` is executed successfully. The decisive probe called
`execve()` from `load_init_program_at_path` and, when it returned, tail-called
the panic screen with the return value:

```
exec errno 0x0
```

`execve()` returning 0 is success: `__mac_execve` has installed the new
image and the caller returns to user mode. An error would return a positive
errno and (on the release path) `load_init_program` would panic with it. The
normal image (no probe) stays on the loader bands because launchd runs without
a display driver/server, not because the kernel stopped.

## Why the earlier probes were confusing

- The release-path exec probes reset on the **0/success** return: the cave's
  reset fired before the kernel could return to user mode. That looked like a
  failure but was a success.
- The default-path sets reset with `ENOENT 2` because DEVELOPMENT
  `load_init_program` first tries `/usr/appleinternal/sbin/launchd.debug` and
  `.development`; those paths do not exist. `launchdsuffix=release` makes the
  first and only attempt `/sbin/launchd`.

## Changes that got here

- `patches/xnu/stack-shift.patch` — whole-stack alignment and
  `unixnu_kernel_stack_shift` (15); the cupid fixture binds AppleMFI's
  `PAGE_SHIFT_CONST` GOT slot to it. This cleared the AMFI exec-path stack
  check.
- `patches/xnu/panic-vinfo.patch` — `_boot_progress_panic_vinfo` with the
  sheng layout, filled after `PE_create_console` by mapping the boot-args
  physical framebuffer with `ml_io_map_wcomb`. The shared panic screen now
  draws; a deliberate `panic("panic-screen-test")` was visible.
- `board.toml` — `panic_screen = true`, no reset probe, kernel arg
  `launchdsuffix=release`.

## Kernel-side boot path now verified

UEFI → UniXNU → raw-FAT payload (CUPIDESP) → DarwinBoot → XNU entry → MMU →
`arm_init` → `machine_startup` → `bsd_init` → source-storage UFS/root mount →
`load_init_program` → `/sbin/launchd` exec success.

## Next

- Userland/display checkpoint: the screen cannot show launchd without a
  framebuffer console/display server. The sheng `BootProgress` page (or an
  equivalent framebuffer checkpoint) is the next diagnostic.
- Data volume and launchd services, then the display/GPU work.

## Evidence images

- `boot-v4-ios27-panic-mapped.img` — normal image; launchd runs, screen on the
  loader bands.
- `boot-v4-ios27-errno-panic.img` — direct readout: prints `exec errno 0x0`.
- `boot-v4-ios27-panic-test2.img` — deliberate panic; prints
  `panic-screen-test`.
