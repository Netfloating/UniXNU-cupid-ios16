# Payload mount contract — 2026-12-08

## Finding

The inherited `patches/unixnu/0002-ramdisk-find-fat-in-initrd.patch` is not the
fix this target needs. Verified against current UniXNU main (`0ae5817`):

- All eight device-local `patches/unixnu/*.patch` fail `git apply --check`.
  They were written against the iOS 27 bring-up tree (~`b6de3eb`, 2026-11).
- `0001` is **upstreamed**: `kernel_symbols()` in `patch-xnu-entry-probe.py`
  now catches non-hex `llvm-nm` header lines itself.
- `0002` is **superseded**: payload mounting no longer scans a raw FAT for a
  boot sector / `CUPIDESP` label. Current main publishes the payload through
  `UniXNURamDiskDxe.PublishInitrd()`, which reads `/chosen/linux,initrd-*`,
  detects the `UNXNFAT1` magic, decodes the chunked FAT and installs a
  read-only block device.

So the real gap was the **board switch**: with no ramdisk encoding selected,
bootimg passes the 176 MiB payload FAT as a raw ramdisk, and the firmware never
enters the `UNXNFAT1` path. This is the modern form of the original
"no filesystem / UniXNU menu has no entries" failure in
`notes/first-uefi-boot-2026-11-07.md`.

## Change

`board.toml`:

```toml
[bootimg.image]
ramdisk_compression = "uefi-chunks"
ramdisk_max_bytes = 268435456
```

`bootimg.py` reads `[bootimg.image]` via `settings()` and, for `uefi-chunks`,
calls `scripts/unixnu/ramdisk.py:encode()` — the `UNXNFAT1` producer. The
firmware decoder's contract is: 24-byte `<8sQII>` header, 1 MiB chunks,
8-byte `(offset,length)` entry table, sector-aligned logical size.

Added `scripts/verify-payload-mount.py`, wired into the CI `validate` job. It
checks the switch, the `CUPIDESP` volume, the menu entry, the format constants,
the upstream source (when `--unixnu PATH` is given) and an encode/decode round
trip (with `--tiano PATH` or `--mock-compress`).

`patches/unixnu/README.md` documents the status of all eight stale patches so
nobody re-applies them against a current checkout. `porting.toml` packaging
area updated with the new paths/evidence.

## Verification (2026-12-08)

1. `scripts/check-repository.py .` — consistent.
2. `scripts/verify-payload-mount.py --unixnu <main> --mock-compress` — all
   checks OK, including a 3-chunk UNXNFAT1 round trip.
3. End-to-end with real mtools on a 176 MiB FAT:
   - `mformat -v CUPIDESP`, populated `EFI/UniXNU/unixnu.toml` and
     `Payloads/kernel.macho` (device layout).
   - `ramdisk.encode()` produced header
     `(b'UNXNFAT1', 184549376, 1048576, 176)` — 176 x 1 MiB chunks.
   - `ramdisk.decode()` then `cmp` — decoded FAT byte-identical to source.
   - `mdir` on the decoded image still lists both files; `mtype` reads the
     `unixnu.toml` `xnu` entry with `path = "Payloads/kernel.macho"`.

   Repro script: `F:\hackios-cupid\payload-verify\run.sh` (uses an identity
   TianoCompress stand-in so no EDK II build is needed; the format logic is
   the real upstream `ramdisk.py`).

## Limits

- This verifies the **packaging and format contract**, not an on-device boot.
  No fastboot was run; no phone was touched.
- The end-to-end FAT used an identity compressor; a release image still needs
  a real EDK II `TianoCompress` and the 20F66 restore image.
- Cupid's UEFI/BootShim/DTB and the rest of chain A are still outstanding
  (see the 2026-12-08 gap assessment in the session memory).
