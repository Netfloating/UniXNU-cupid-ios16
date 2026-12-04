# Build and verification status

Updated 2026-11-07.

## Repositories

| Repository | Commit | CI |
| --- | --- | --- |
| https://github.com/obaosp/UniXNU-sm8450-common | `52be0272a51cc51b9acf10fc5355179b3de332ac` | `dts` workflow: **success** (run 42369150437) |
| https://github.com/obaosp/UniXNU-cupid | `46ff935c7fe134f2b7153340df2177ea841b590e` | `Device documentation`: **success** (run 42369169857) |

## Host verification (this machine)

### TOML

```
ok UniXNU-cupid/board.toml schema_version= 2
ok UniXNU-cupid/feeds.toml
ok UniXNU-cupid/porting.toml schema_version= 1
ok UniXNU-cupid/profiles/os/ios-27.0.1-24A446/profile.toml
ok UniXNU-sm8450-common/soc.toml schema_version= 2
```

### Device trees

```
$ printf '/dts-v1/;\n/include/ "sm8450.dtsi"\n' > /tmp/dtscheck/soc.dts
$ dtc -I dts -O dtb -o /tmp/dtscheck/sm8450.dtb -i dts /tmp/dtscheck/soc.dts
soc dtsi ok

$ dtc -I dts -O dtb -o /tmp/dtscheck/cupid.dtb \
      -i ../UniXNU-sm8450-common/dts dts/cupid.dts
cupid dts ok
```

### Resolver

```
$ python3 ./unixnu defconfig cupid_ios27_defconfig -D ../../port/UniXNU-cupid
unixnu: on Linux the kernel step uses the toolchain of scripts/linux/setup-toolchain.py; ...
-- configuration cupid_ios27_defconfig -> .../out/cupid/ios-27.0.1-24A446/cupid_ios27/.config

$ python3 ./unixnu status --json -D ../../port/UniXNU-cupid
exit=0
'ios-27.0.1-24A446'      present=True
'arm64e'                 present=True
'sm8450'                 present=True
'cupid_ios27'            present=True
'SM8450'                 present=True
```

Resolved output path: `out/cupid/ios-27.0.1-24A446/cupid_ios27/` —
the OS is the **iOS** profile, not `ipados-27.0.1-24A446`.

Profiles in the resolved configuration:

```
arch:   profiles/arch/arm64e
soc:    UniXNU-sm8450-common
os:     profiles/os/ios-27.0.1-24A446
device: UniXNU-cupid
```

### Porting record

```
$ python3 scripts/porting-record.py check --device ../../port/UniXNU-cupid
cupid: 13 structured areas checked
check_exit=0
```

## macOS build (kernel + package + firmware)

Workflow: `.github/workflows/macos.yml`, run
[`42371720139`](https://github.com/obaosp/UniXNU-cupid/actions/runs/42371720139)
on `macos-26` at commit `14ab2c0527b2b808ac94afd66025fa56238b9168`.

Result: **success** in 19m5s. All three stages green:

| Stage | Command | Output |
| --- | --- | --- |
| kernel + prelink | `./unixnu build kernel -D ../device` | `kernel.macho` sha256 `ac358a47682ac61c6da8ba10eb398224f975f020738eb8c8ffe8ec63772b2614` |
| package | `./unixnu build package -D ../device` | `out/cupid/ios-27.0.1-24A446/cupid_ios27/package/Build/Out` |
| firmware | `./unixnu build firmware -D ../device --uefi ../uefi-cupid` | `uefi-cupid/Build/cupidPkg/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd` |

Firmware build line:

```
build -p Platforms/Xiaomi/cupidPkg/cupid.dsc -a AARCH64 -b DEBUG -t CLANGPDB -n 3 \
  -D FD_BASE=0xa7100000 -D FD_SIZE=0x300000 -D FD_BLOCKS=768 \
  -D ENABLE_SECUREBOOT=1 -D DEVICE_MODEL=cupid -D MEMORY_PROTECTION=TRUE \
  -D SHIP_MODE=FALSE -D BUILDID_STRING=cupid-ios27
```

The 70-patch XNU series applied in arch → soc → os → device order, the
iPhone17,2 fileset reference was built, and prelink ran with AMFI early init
`0xfffffff00921000c`.

### Earlier kernel-only run

`42369952333` at commit `4cd54a6` produced `kernel.macho` sha256
`f43096cba022bf9f7427c2876cd94a88b3680662e0d04d12fccb628ab5e0b3fa`.
The hash differs between runs; the run-specific value is the artifact identity.

Reproduce the patch order without a compiler:

```sh
cp -a build/unixnu-ios/out/feeds/xnu-3199e8bc /tmp/xnu-check
bash tools/replay-patches.sh /tmp/xnu-check
```

## Firmware repository

`https://github.com/obaosp/uefi-cupid` — fork of `UniXNU/uefi-sheng` at
`sheng`, commit
`bce96f77d07ec90a516432df466b8cd3af7272fc`.

Added `Platforms/Xiaomi/cupidPkg`:

- `cupid.dsc` includes `WaipioPkg/WaipioPkg.dsc.inc` (SM8450, 8 cores,
  GIC `0x17100000`).
- `CUPID_VENDOR_HW = 0`, `USE_CUSTOM_DISPLAY_DRIVER = 0`: no `Binaries/cupid`
  required; `SimpleFbDxe` publishes a GOP on ABL's 1080x2400 scan-out.
- Components: `UniXNUPkg` application + `UniXNUDxe` + `UniXNURamDiskDxe`,
  `DarwinBoot`, plus the generic UEFI/DXE set.
- `Resources/Configs/cupid.toml`: FD `0xA7100000` + `0x300000`, boot image
  header v0, 4096-byte pages.
- `Library/MemoryMapLib` and `ConfigurationMapLib` are the SM8450 **ingres**
  tables; the platform README marks them REQUIRED to replace with cupid's
  stock `uefiplat.cfg`.

Static validation (this host):

```
checked 71 INF references; unresolved: none
DeviceBuild.py compiles
```

CI now checks out `uefi-cupid` + its submodules and runs
`./unixnu build firmware -D ../device --uefi ../uefi-cupid` after kernel and
package (run `42371720139`).

## SM8450 UFS component (started)

`package/Sm8450Ufs/Sm8450UfsRegs.h` — the first SM8450 UFS component:

- nine GCC branch offsets `0x87018 … 0x870d4`, GDSC `0x87004`
- UFS host `0x1d84000`, PHY `0x1d87000` (not SM8550's `0x1d80000`)
- read-only `probe()` over a mapped window; no hardware writes
- `Sm8450Ufs/tests/check-sm8450-ufs-regs.cpp` rejects any SM8550 `0x77xxx`
  or `0x9e000` value

CI (`ufs-regs`, run `42375650782`, ubuntu, commit `202cd60`):

```
c++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0
SM8450 UFS register table: 9 branches, all checks passed
```

## Firmware DTB (cupid)

`scripts/build-cupid-dtb.sh` preprocesses the open-source LineageOS tree with
`cpp`, compiles with `dtc -@`, and merges the cupid overlay onto the waipio
base with `fdtoverlay`.

Local result:

```
cupid.dtb: 450437 bytes
sha256 dbf94038b2c889af20b649be9b02d16e32874683183bb42fe555cedea88b4970
```

The same hash is produced by merging the stock `vendor_boot.img` waipio DTB
with cupid's overlay extracted from the stock `dtbo.img`, so the open-source
build reproduces the vendor tree byte-for-byte. Verified nodes: CS35L41
speakers (6), FTS touch (`fts@0`), splash `0xb8000000 + 0x2b00000`.

## SM8450 UFS command path

`package/Sm8450Ufs/Sm8450UfsHci.h` adds the UFSHCI 4.x command path:

- registers `HCE 0x34`, `IS 0x20`, controller status `0x30`, UIC `0x90`,
  transfer-list base `0x50/0x54`, doorbell `0x58` (from Linux `ufshci.h`)
- `enable()`/`disable()` with bounded polling, UIC `DME_GET`/link startup,
  transfer-list base, doorbell ring/clear
- `Utrd` pinned to 32 bytes (UCD base at 16, PRDT at 28)
- command UPIU with `READ CAPACITY(10)` and `TEST UNIT READY`
- `qcom,sm8450-ufshc` compatible match

CI (`ufs-regs`, run `42376237330`, commit `4730e3b`):

```
SM8450 UFS: 9 GCC branches, UFSHCI command path checks passed
```

The test includes a fake controller and a stuck controller that must time out
rather than spin. The first attempt failed on a 40-byte `Utrd` (C bitfield
padding); keeping DW0-3 as raw words fixed it.

## Payload blocker fixed

Run `42380113240` reached the payload step and failed inside UniXNU's
`patch-xnu-entry-probe.py`:

```
ValueError: invalid literal for int() with base 16: 'Symbols'
  table.setdefault(int(parts[0], 16), parts[2])
```

`llvm-nm` prints a three-token header line for the prelinked fileset kernel.
The device repo carries
`patches/unixnu/0001-patch-xnu-entry-probe-skip-nm-headers.patch`; the workflow
applies `patches/unixnu/*.patch` to the UniXNU checkout before building.

Verified with a fake `llvm-nm`:

```
Symbols:
0000000000001000 T _foo
0000000000002000 T _bar
→ {'0x1000': '_foo', '0x2000': '_bar'}
PASS: non-hex nm header skipped
```

The rerun is `42381651040` (DTB → kernel → package → firmware → payload →
boot image).

## Not verified

Nothing below is claimed as working until the phone is attached:

- arm64e PAC requirement checks.
- firmware build (`uefi-cupid` does not exist).
- payload, userdata and boot image.
- storage, display, input, GPU, network, audio, power.

## First device boot: UEFI works, payload not yet

`boot-v4.img` (186040320 bytes, sha256
`72814ad98e0a1b813b6aa6f7b3db5845e5e54e7b2dd33e354572c51cc8257a52`) booted on
cupid: BootShim → cupidPkg UEFI → SimpleFbDxe → UniXNU menu. Header v4 is
required; v0 stayed in fastboot.

The menu found no payload. Slow-console video shows:

```
UNIXNURAMDISK: device tree at 0x8C172000, 773371 bytes
UNIXNURAMDISK: initrd block device 0x8C373000 size 0xBC8BE00 Status = Success
```

197 MiB is our 176 MiB payload plus the stock vendor ramdisk, and the vendor
ramdisk is first, so FAT sees a cpio. `patches/unixnu/0002` makes the driver
scan for the FAT boot sector; the rebuild is running.
