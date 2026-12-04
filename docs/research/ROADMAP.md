# Roadmap to a full cupid port

Ordered by dependency. Each milestone names the `porting.toml` area that must
move and the evidence it needs.

## 0. Host foundation — done

- iOS 27 (iPhone17,2) profile vendored and installable.
- SM8450 SoC repository with sourced register values.
- Device repository resolves to `ios-27.0.1-24A446 / arm64e / sm8450`.
- Porting record passes, SoC DTS compiles, repos published.

## 1. Kernel build and prelink — in CI

`macos.yml` builds arm64e XNU against xnu-12377.121.6 with the Darwin 26
patches and prelinks it against the iPhone17,2 kernelcache.

Evidence: green Actions run, `kernel.macho` size and prelink log.

## 2. Phone access and arm64e gate — blocked on hardware

- Dump `ID_AA64ISAR1_EL1` / `ID_AA64ISAR2_EL1` on all 8 cores.
- Write the five PAC key registers at EL1; confirm no trap.
- Execute `PACIA`/`AUTIA` at EL0 and EL1 on every core.
- Confirm native 4 KiB stage 1.
- Dump the UEFI memory map and the `userdata` GPT entry.

Evidence: UART logs and register dumps in `porting.toml` (`cpu`, `memory`,
`storage` areas).

## 3. Firmware (`uefi-cupid`)

- Fork `uefi-sheng`; add `Platforms/Xiaomi/cupidPkg`. **Done and building.**
- Extract `Binaries/cupid` from the HyperOS fastboot archive (ABL, XBL, UEFI).
- Embed UniXNU, UniXNUDxe, DarwinBoot, UniXNURamDiskDxe, DiskIoDxe, FAT.
- Build the firmware DT (live ABL FDT or extracted cupid DTB). **Done: reproducible
  from the LineageOS tree, byte-identical to the stock merge.**

Evidence: FD built, memory map preserved, menu shown on the phone.

## 4. Storage (`storage`)

- Started: `package/Sm8450Ufs/Sm8450UfsRegs.h` with the nine `0x87xxx`
  branches, GDSC `0x87004`, HC `0x1d84000`, PHY `0x1d87000`; host test green.
- Next: match `qcom,sm8450-ufshc`, the HCS/UTRD/HCQ command path, SMMU stream
  and the GPT/userdata window.
- Enable `ufs`/`ufsphy`, read capacity/GPT, mount OS/SystemOS on userdata.

Evidence: host register log + device read of known blocks.

## 5. Display (`display`)

- Port `build-gop-legacy-display-27.py` to a d94ap display ABI record.
- Bind the L3 panel timings (1080x2400, 60/90/120 Hz), backlight and
  `artwork-device-subtype` correction from 2868 to 2400.

## 6. Input (`input`)

- Model QUPv3 SE4 SPI + TLMM in SM8450.
- FTS transport, `st_fts_l3.ftb`, coordinate map 10800x24000 -> 1080x2400.
- Power/volume keys on PM8550/PMK8550.

## 7. GPU (`gpu`)

- Add an Adreno 730 component (GMU 730.1 command DB, RSCC/PDC `0xb290000`).
- Port the ioaccelerator ABI to d94ap; keep Adreno740 off the 730.

## 8. Network and Bluetooth (`network`)

- Confirm WCN6750 vs WCN6855 from vendor firmware/DTB.
- Add bus + firmware staging + OS interface.

## 9. Audio and power (`audio`, `power`)

- ADSP firmware, CS35L41 speakers, LPASS routes.
- PM8550/PMK8550 rails, battery profile, sleep/resume.

## 10. Full packaging

- `scripts/package.sh --os 27 --uefi ../uefi-cupid` with the platform seed.
- Published `boot.img`, `payload.img`, `kernel.macho`, manifest.
- Device record updated to `device-verified` with logs.

## Ordering rule

Do not enable a peripheral before its component exists; a DTS node with no
kext only publishes resources nothing claims. Do not claim `implemented`
without source evidence or `device-verified` without a device log.
