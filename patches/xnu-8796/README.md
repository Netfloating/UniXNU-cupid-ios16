# XNU 8796.101.5 patch series

This directory is the complete, device-local patch series for the iOS 16.5
cupid target. `board.toml` references only `device:patches/xnu-8796/series`:
the arch, SoC and OS series in UniXNU main still target xnu-10063 and must not
be applied to 8796.

Provenance:

* The first 64 entries are the rebased series from `UniXNU-NX769J/patches/xnu`,
  which was verified to apply in order to xnu-8796.101.5. See
  `profiles/os/ios-16.5-20F66/patch-rebase.md` for the rebase notes.
* The six `cupid-*` entries come from `UniXNU-cupid/patches/xnu`. Five of them
  apply cleanly to the pristine xnu-8796.101.5 tree; `cupid-ufs-read.patch`
  requires `cupid-ufs-probe.patch` first (the series order does that), and the
  `IOKitBSDInit.cpp` hunk was additionally checked after
  `offline-owner-boot-manifest.patch`.

The UFS hooks are diagnostic: they are gated by `unixnu-ufs-probe` and
`unixnu-ufs-read` boot arguments and are not enabled by default in
`board.toml`. They do not replace the ShengUfs driver.

Kernel-side changes that only exist for the iOS 27 kernel (`image4-flags-shim`,
`fileset-register-report`, `no-assert-strings`, `panic-vinfo`,
`timers-avoid-trapped-physical-timer`, `source-storage-runtime`) were **not**
carried over: they do not apply to 8796 and belong to the 24A446 profile.
