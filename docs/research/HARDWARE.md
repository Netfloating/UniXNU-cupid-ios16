# Hardware evidence — Xiaomi 12 (cupid), SM8450

Every value below has a named source. Anything not listed is still unknown and
must be measured on the phone, not inferred.

## Sources used

| Source | What it provides |
| --- | --- |
| `torvalds/linux` `arch/arm64/boot/dts/qcom/sm8450.dtsi` @ `f1586048fb1dabb91c82fbe11557e505587973d3` | SoC CPU MPIDRs, GIC windows, UFS HC/PHY, Adreno 730/GMU/SMMU, timer |
| LineageOS `android_kernel_xiaomi_sm8450-devicetrees` (`qcom/cupid-sm8450.dtsi`, `qcom/waipio.dtsi`) | msm-id, touch, panel, PMIC wiring |
| LineageOS `android_kernel_xiaomi_sm8450-devicetrees` (`qcom/display/display/waipio-sde-display.dtsi`) | cont-splash region |
| LineageOS `android_device_xiaomi_cupid` (`proprietary-firmware.txt`, `board-info.txt`) | firmware partition inventory, board match |
| UniXNU docs `porting/arm64e.md` | PAC requirements and supported-device rules |

## Confirmed values

| Item | Value | Source |
| --- | --- | --- |
| Platform / msm-id | waipio / `457` (`0x1C9`) | `waipio.dtsi` `qcom,msm-id` |
| CPU topology | 4x A510, 3x A710, 1x X2 | SM8450 product definition; MPIDRs 0x000-0x700 |
| Timebase | 19.2 MHz | `sm8450.dtsi` |
| GIC distributor | `0x17100000`, size `0x10000` | `sm8450.dtsi` |
| GIC redistributors | `0x17180000`, size `0x200000`, stride `0x40000` | `sm8450.dtsi` |
| UFS HC | `0x1d84000`, size `0x3000`, SPI 265 | `sm8450.dtsi` |
| UFS PHY | `0x1d87000`, size `0x1000` | `sm8450.dtsi` (SM8550 uses `0x1d80000`) |
| Adreno 730 | `0x3d00000` + `0x3d9e000` + `0x3d61000`, SPI 300 | `sm8450.dtsi` |
| GMU 730.1 | `0x3d6a000`, `0x3d50000`, `0xb290000`, SPI 304/305 | `sm8450.dtsi` (SM8550 PDC is `0xb280000`) |
| GPU SMMU | `0x3da0000`, size `0x40000` | `sm8450.dtsi` |
| cont-splash | `0xb8000000`, size `0x2b00000` | `waipio-sde-display.dtsi` |
| Panel | "Xiaomi 42 02 0a", 1080x2400, DSI cmd + DSC, 60/90/120 Hz | `dsi-panel-l3-42-02-0a-dsc-cmd.dtsi` |
| Touch | ST FTS over QUPv3 SE4 SPI, IRQ GPIO 21, reset GPIO 20, `st_fts_l3.ftb` | `cupid-sm8450.dtsi` |
| Touch scaling | `fts,x-max = 10800`, `fts,y-max = 24000` | `cupid-sm8450.dtsi` |
| Speakers | Cirrus CS35L41 | `cupid-sm8450.dtsi` |
| PMIC | PM8550 / PMK8550 | vendor DTS filename + board-info |

## SM8450 vs SM8550 UFS clock registers

ShengUfs hardcodes SM8550 GCC offsets. SM8450 (waipio) uses a different block,
so the driver cannot be pointed at `qcom,sm8450-ufshc` without a per-SoC table.

| Branch | SM8450 (`gcc-sm8450.c`) | SM8550 (`GccUfs.h`) |
| --- | --- | --- |
| `ufs_phy_axi` | `0x87018` | `0x77018` |
| `ufs_phy_ahb` | `0x87020` | `0x77024` |
| `ufs_phy_tx_symbol_0` | `0x87024` | `0x77028` |
| `ufs_phy_rx_symbol_0` | `0x87028` | `0x7702c` |
| `ufs_phy_unipro_core` | `0x87064` | `0x77068` |
| `ufs_phy_ice_core` | `0x8706c` | `0x77074` |
| `ufs_phy_phy_aux` | `0x870a4` | `0x770b0` |
| `ufs_phy_rx_symbol_1` | `0x870c0` | `0x770cc` |
| `aggre_ufs_phy_axi` | `0x870d4` | `0x770e4` |
| `ufs_phy_gdsc` | `0x87004` | `0x77004` |

SM8450 has a single `ufs_phy_gdsc`; there is no `UFS_MEM_PHY_GDSC` entry.
Source: `drivers/clk/qcom/gcc-sm8450.c` (torvalds/linux) against
`ShengUfs/GccUfs.h`. This is the concrete work item for the storage milestone.

## Device-confirmed (2026-11-07, PixelOS + KernelSU root)

Full raw log: `port/UniXNU-cupid/notes/device-2026-11-07.md`.

| Fact | Value |
| --- | --- |
| `soc_id` / revision | `457` / `2.2` → **Waipio v2** |
| Boot DTB index | `ro.boot.dtb_idx = 10` (Waipio v2 entry) |
| CPU | 8 cores; every core reports `paca pacg` (FEAT_PAuth address+generic) |
| Hypervisor | **Gunyah** at EL2 (`/sys/hypervisor/type=gunyah`, api 1, variant 81) |
| UFS | `1d84000.ufshc ufs_mem`, `ufs_ice 0x1d88000`, `ufs_ice_hwkm 0x1d90000`, PHY `0x1d87000` |
| userdata | `sda38`, start512 `25362432`, size512 `466862040` → LBA `3170304..61528058` @4096 |
| Largest RAM run | `0x840000000-0x97fffffff` (5 GiB), reserved tail from `0x96ef68000` |
| Live DT identity | model `Cupid based on Qualcomm Technologies, Inc SM8450`, compatible `qcom,waipio-mtp qcom,waipio qcom,mtp` |
| Panel | `msm_drm.dsi_display0=qcom,mdss_dsi_l3_42_02_0a_dsc_cmd` |
| cpuid / serial | `0x0000043252a25a21` / `1cb22738` |

Consequences already applied: `owned_memory_size = 0x12e000000`,
`userdata 3170304..61528058`, `vmm-present = 1`, DTB built from
`waipio-v2.dts`.

The PAC **key-write trap** test is still outstanding: `paca pacg` only proves
the feature is implemented. Gunyah may set `HCR_EL2.APK/API`; only booting our
image can show whether the EL1 key registers trap.

The open-source DTB is **not** byte-identical to the stock vendor base: our
`waipio-v2 + cupid` merge is 450853 bytes (sha256 `6246e11c…`), while the stock
`vendor_boot` base + `dtbo` merge is 956745 bytes (sha256 `ea574733…`). The
stock base is a larger vendor tree; the live tree's identity is available from
`/sys/firmware/devicetree/base`.

## Unknown — must be measured on the phone

| Item | Why it matters | Next measurement |
| --- | --- | --- |
| PAC: `ID_AA64ISAR1_EL1` APA/API/GPA/GPI or `ID_AA64ISAR2_EL1` APA3/GPA3 | arm64e is only valid if every enabled CPU implements PAuth | read the registers from firmware/EL1 |
| `APIA/APIB/APDA/APDB/APGAKey` writes at EL1 | hypervisor may trap them (`HCR_EL2.APK/API`) | write each key, read back, check no trap |
| `PACIA`/`AUTIA` at EL0 and EL1 | profile assumption | execute a sign/verify pair on every core |
| Native 4 KiB stage 1 | XNU 4 KiB tables | check TCR/ID register and map a 4 KiB page |
| UEFI memory map | `owned_memory_size` is a 4 GiB placeholder | dump the live map |
| UFS LUN 0 GPT / userdata window | userdata image geometry | `sgdisk -p` equivalent on device |
| WLAN chipset | WCN6750 vs WCN6855 | read vendor firmware names / stock DTB |
| Platform seed | baked into payload, never committed | owner-provided 8 hex digits |

## arm64e gate (from unixnu.com/porting/arm64e)

The port must not claim arm64e until all of these pass and are recorded in
`porting.toml`:

1. Every enabled CPU implements FEAT_PAuth with address and generic keys.
2. XNU runs at EL1 and can write `APIAKey`, `APIBKey`, `APDAKey`, `APDBKey`,
   `APGAKey` without trapping.
3. `PACIA` changes a pointer and `AUTIA` restores it on every core at EL1/EL0.
4. Native 4 KiB stage 1 translation.
5. The SoC support exists (this repository).

If a hypervisor clears `HCR_EL2.APK`/`API`, cupid cannot use arm64e and the
port falls back to an arm64 target (iOS 18 ceiling). That would be a project
level change, not a workaround.

## iOS 27 vs iPadOS 27

- Same release build `24A446`; same public XNU source `xnu-12377.121.6`.
- Different IPSW: iPhone17,2 `D94AP` vs iPad17,3 `J820AP`.
- Different original kexts and ADT identity. A phone must present `D94AP`;
  iPad idiom, display subtype and product identity are wrong for cupid.
- The iOS profile lives in `port/UniXNU-cupid/profiles/os/ios-27.0.1-24A446`
  and is installed by `scripts/install-os-profile.sh`.

## Reproduction commands

```sh
# SoC and board device trees
export PATH="/path/to/dtc:$PATH"
printf '/dts-v1/;\n/include/ "sm8450.dtsi"\n' > /tmp/soc.dts
dtc -I dts -O dtb -o /tmp/sm8450.dtb -i port/UniXNU-sm8450-common/dts /tmp/soc.dts
dtc -I dts -O dtb -o /tmp/cupid.dtb -i port/UniXNU-sm8450-common/dts port/UniXNU-cupid/dts/cupid.dts

# Resolver
cd build/unixnu-ios
python3 ./unixnu defconfig cupid_ios27_defconfig -D ../../port/UniXNU-cupid
python3 ./unixnu status --json -D ../../port/UniXNU-cupid
python3 scripts/porting-record.py check --device ../../port/UniXNU-cupid
```
