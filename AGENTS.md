# Device agent guide — cupid / iOS 16.5

This repository owns one board: Xiaomi 12 (`cupid`, SM8450). Shared platform
description lives in `UniXNU-sm8450-common`; drivers live in component
repositories; the iPhone 16.5 OS profile lives in this repository until
upstream ships one.

## Non-negotiables

- **iPhone X identity, iOS 16.5 build.** The target is `ios-16.5-20F66`
  (Darwin 22.5.0, XNU 8796.101.5) with iPhone10,3 / D22AP ADT values. Do not
  switch to an iPad profile, and do not mix 20F66 userland with the 24A446
  kernel: prelink addresses, roots and kext ABIs are version bound.
- **Never guess a hardware value.** Cite mainline, vendor DTS or a measurement
  in `porting.toml`. SM8450 differs from SM8550 (UFS PHY `0x1d87000`, GMU PDC
  `0xb290000`); copying SM8550 values is a bug.
- **Do not point Adreno 740 at an Adreno 730**, and do not enable
  `CONFIG_XNU_NATIVE_ADRENO` until an Adreno730 component exists.
- **Use the waipio-adapted ShengUfs in this tree.** The catalog copy matches
  `qcom,sm8550-ufshc` and hardcodes SM8550 GCC offsets.
- **Apple inputs are never committed.** Kernelcache, IPSW members, trust caches
  and seeds stay out of Git and CI artifacts.

## Read first

| Task | Reading |
| --- | --- |
| Every change | https://unixnu.com/porting/ , this `porting.toml` |
| OS profiles | https://unixnu.com/porting/device-repository |
| Board config | https://unixnu.com/porting/device-repository |
| Device tree | https://unixnu.com/porting/device-tree |
| Storage | https://unixnu.com/porting/ufs |
| Display / input / GPU | https://unixnu.com/porting/display , /input , /gpu |
| Images | https://unixnu.com/building |
| Bring-up | https://unixnu.com/porting/bring-up |

## Workflow

1. Install the profile: `scripts/install-os-profile.sh ../UniXNU`.
2. Resolve: `./unixnu defconfig cupid_ios16_defconfig -D ../UniXNU-cupid-ios16`,
   `./unixnu fetch -D ../UniXNU-cupid-ios16`,
   `./unixnu status --json -D ../UniXNU-cupid-ios16`.
3. Kernel: `./unixnu build kernel -D ../UniXNU-cupid-ios16 --ipsw /path/to/20F66.ipsw`,
   or rely on `.github/workflows/build-ios16.yml`.
4. Update the owning `[[area]]` in `porting.toml` (findings or evidence) with
   every code change, then run
   `python3 ../UniXNU/scripts/porting-record.py check --device .`.
5. Record device results separately, with the command, full revision and an
   accessible log. `planned` is honest; do not inflate status.

## Device gates

Before a kernel result is trusted, record the 8796 milestones: XNU links with
the full rebased series, prelink completes against the 20F66 kernelcache, UFS
publishes a root IOMedia, and launchd starts. Anything beyond that needs a
device log.
