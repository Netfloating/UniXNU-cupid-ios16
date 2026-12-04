# Project goal

**Fully port UniXNU to the Xiaomi 12 (`cupid`, Qualcomm SM8450) booting
iOS 27 — arm64e, iPhone-flavoured identity — with all fixes.**

Explicit constraints established with the owner:

- The OS is **iOS 27**, not iPadOS 27. The device is a phone, so the ADT
  identity, IPSW and original kexts are iPhone (`iPhone17,2` / `D94AP`).
- Follow the arm64e porting rules: <https://unixnu.com/porting/arm64e>.
- Use GitHub and GitHub Actions for builds, especially the macOS-only XNU
  kernel and prelink steps.
- Storage budget: 30 GiB.
- Keep work cleanly separated by directory (see below).

## Layout

| Directory | Purpose |
| --- | --- |
| `upstream/` | Read-only reference clones (UniXNU, sheng, SM8550, LineageOS cupid DTS) |
| `port/UniXNU-sm8450-common/` | New SoC repository (SM8450 platform support) |
| `port/UniXNU-cupid/` | New device repository (board, iOS 27 profile, CI) |
| `build/` | Scratch checkouts used to validate the repos (not published) |
| `notes/` | Hardware evidence, decisions, blocker log |

## Why an iOS 27 profile is vendored

UniXNU main ships only `ipados-17.7.11`, `ipados-26.5.2` and
`ipados-27.0.1`. iOS 27.0.1 and iPadOS 27.0.1 share build **24A446** and the
same public XNU source (`xnu-12377.121.6`), so the OS patch series is shared;
only the IPSW, original kexts and ADT identity differ. The iOS profile in
`port/UniXNU-cupid/profiles/os/ios-27.0.1-24A446/` was reconstructed from the
published UniXNU-ishtar patches (iPhone17,2 pins, AMFI address, root UUIDs,
ABI classes) and is installed into the UniXNU checkout by
`scripts/install-os-profile.sh`.

## Status

| Milestone | Evidence |
| --- | --- |
| iOS 27 profile reconstructed and installable | `profiles/os/ios-27.0.1-24A446/profile.toml` |
| SM8450 SoC repo with sourced register values | `port/UniXNU-sm8450-common/dts/sm8450.dtsi` |
| Device repo resolves (defconfig/status) | run log in `notes/` |
| Kernel + prelink on macOS CI | **green**: run `42369952333`, `kernel.macho` sha256 `f43096cb…`, 15m13s |
| Package (`UniXNU.efi`) + firmware (`SILICIUM_UEFI.fd`) | **green**: run `42371720139`, 19m5s |
| cupid firmware DTB reproducible | `scripts/build-cupid-dtb.sh`, sha256 `dbf94038…` (matches stock merge) |
| SM8450 UFS register module | `package/Sm8450Ufs`, CI `ufs-regs` green (9 branches) |
| SM8450 UFSHCI command path | `Sm8450UfsHci.h`: enable/UIC/doorbell/UTRD/UPIU, host test green |
| Firmware repository with cupidPkg | `obaosp/uefi-cupid` `bce96f7`: 71/71 INF refs resolve |
| Device bring-up | **blocked: no phone attached to this host** |

## Hard blocker

The build host has no `adb`, `fastboot` or `/dev/bus/usb`, so the arm64e PAC
requirement checks, the memory-map dump, firmware extraction and the first boot
must happen on a machine with the phone attached. Everything host-side is
prepared for that handoff.
