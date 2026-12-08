# Device-local UniXNU patches — status

These patches were inherited from the `obaosp/UniXNU-cupid` iOS 27 bring-up
(2026-11, UniXNU main around `b6de3eb`). They are applied by hand to the UniXNU
checkout in the upstream macOS workflow — they are **not** part of
`[kernel] patch_series` (which only carries `device:patches/xnu-8796/series`).

Verified 2026-12-08 against current UniXNU main (`0ae5817`): **none of the
eight patches apply cleanly**. Upstream has moved on. Do not `git apply` this
directory as a batch against a current checkout; it will fail.

| Patch | Target | Status on current main |
| --- | --- | --- |
| `0001-patch-xnu-entry-probe-skip-nm-headers` | `scripts/patch-xnu-entry-probe.py` | **Upstreamed**: `kernel_symbols()` now wraps `int(parts[0], 16)` in `try/except ValueError`. No action needed. |
| `0002-ramdisk-find-fat-in-initrd` | `package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c` | **Superseded**: payload mount now uses the `UNXNFAT1` chunked format (`scripts/unixnu/ramdisk.py`), which `PublishInitrd()` decodes natively. The FAT-scan/label-scan hack is obsolete. Enabled here via `[bootimg.image] ramdisk_compression = "uefi-chunks"`; see `scripts/verify-payload-mount.py`. |
| `0003-panic-screen-trim` | `scripts/xnu-panic-screen.c` | Needs rebase if panic-screen trimming is still wanted. |
| `0004-owner-cache-diagnostic` | `patches/xnu-12377/offline-owner-systemos-mount.patch` | iOS 27 sheng owner-chain diagnostic; not applicable to the iOS 16.5 profile. |
| `0005-owner-boot-manifest-seeded` | `patches/xnu-12377/offline-owner-systemos-mount.patch` | Same as 0004; iOS 27 owner-chain only. |
| `0006-boot-progress-panic-context` | `patches/xnu-12377/zzz-boot-progress.patch` | Needs rebase if boot-progress context is still wanted. |
| `0007-data-seed-direct-size` | `scripts/make-data-seed.py` | Needs rebase if the direct-size Data seed path is used. |
| `0008-keystore-probe` | `scripts/build-sheng-source-storage.py` | iOS 27 sheng source-storage/AppleKeyStore probe; not applicable to iOS 16.5. |

## What this means for the iOS 16.5 target

The one patch that mattered for **payload mounting** — 0002 — is already
superseded by upstream. The device repo does not need to carry a stale FAT
scanner: it needs to select the `uefi-chunks` ramdisk encoding, which is now in
`board.toml` and checked by `scripts/verify-payload-mount.py` in CI.

The remaining patches are diagnostics for the iOS 27 sheng owner/storage chain.
They are kept for provenance only and are deliberately not applied to the
iOS 16.5 build. Rebase them individually against a pinned UniXNU revision if a
specific diagnostic is needed; record the revision in `porting.toml`.
