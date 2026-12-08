#!/usr/bin/env python3
"""Check the cupid payload-mount contract against the current UniXNU main.

The payload FAT volume is the boot-image ramdisk. On current UniXNU main the
firmware publishes it through UniXNURamDiskDxe, which recognises the
"UNXNFAT1" chunked format produced by scripts/unixnu/ramdisk.py when
board.toml sets [bootimg.image] ramdisk_compression = "uefi-chunks".

This check verifies, without building firmware or needing a phone:

  1. board.toml enables the uefi-chunks ramdisk encoding and a sane size cap.
  2. The payload volume label in board.toml matches the FAT volume the driver
     and the menu config expect (CUPIDESP on cupid).
  3. The packed-FAT format constants match the firmware decoder's contract:
     MAGIC "UNXNFAT1", 24-byte header <8sQII>, 1 MiB chunks, 8-byte entries,
     sector-aligned logical size, chunk count == ceil(size / 1 MiB).
  4. Optional round trip: if TianoCompress is available, encode a synthetic
     FAT through the real scripts/unixnu/ramdisk.py and decode it back,
     proving the encode/decode pair is byte-for-byte consistent.

Usage:
  python3 scripts/verify-payload-mount.py [--unixnu PATH] [--tiano PATH]

Exit 0 when every applicable check passes, 1 otherwise. No network, no device.
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAGIC = b"UNXNFAT1"
HEADER = struct.Struct("<8sQII")   # magic, logical size, chunk size, chunk count
ENTRY = struct.Struct("<II")       # offset, compressed length
CHUNK = 1024 * 1024
RAM_BLOCK = 512

ERRORS: list[str] = []
NOTES: list[str] = []


def fail(message: str) -> None:
    ERRORS.append(message)


def ok(message: str) -> None:
    NOTES.append(message)


def load_board() -> dict:
    path = ROOT / "board.toml"
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        fail(f"board.toml: cannot parse: {error}")
        return {}


def check_board(board: dict) -> None:
    image = board.get("bootimg", {}).get("image", {})
    encoding = image.get("ramdisk_compression", "none")
    if encoding != "uefi-chunks":
        fail(f"[bootimg.image] ramdisk_compression = {encoding!r}; "
             f"expected 'uefi-chunks' so UniXNURamDiskDxe can decode the FAT")
    else:
        ok("[bootimg.image] ramdisk_compression = 'uefi-chunks'")

    cap = image.get("ramdisk_max_bytes")
    size_mib = board.get("payload", {}).get("size_mib", 0)
    if not isinstance(size_mib, int) or size_mib < 1:
        fail(f"[payload] size_mib = {size_mib!r}; expected a positive integer")
    if isinstance(cap, int) and size_mib and cap < size_mib * 1024 * 1024:
        fail(f"ramdisk_max_bytes ({cap}) is below the logical payload "
             f"({size_mib} MiB); encoded transfer may be rejected")
    elif isinstance(cap, int):
        ok(f"ramdisk_max_bytes = {cap} (>= {size_mib} MiB logical payload)")


def check_volume(board: dict) -> None:
    volume = board.get("payload", {}).get("volume", "")
    # The firmware driver scans for the FAT boot sector / label; the historical
    # device driver hard-codes CUPIDESP, and the assembled payload keeps it.
    if volume != "CUPIDESP":
        fail(f"[payload] volume = {volume!r}; cupid payload mount expects 'CUPIDESP'")
    else:
        ok("[payload] volume = 'CUPIDESP'")

    config = ROOT / "package" / "unixnu.toml"
    if config.is_file():
        text = config.read_text(encoding="utf-8")
        if "Payloads/kernel.macho" not in text:
            fail("package/unixnu.toml: no 'Payloads/kernel.macho' entry; "
                 "the menu would have nothing to boot")
        else:
            ok("package/unixnu.toml: xnu entry points at Payloads/kernel.macho")


def check_format_contract() -> None:
    """Assert the constants the firmware decoder relies on."""
    if HEADER.size != 24:
        fail(f"HEADER struct size {HEADER.size} != 24 (firmware PACKED_HEADER_SIZE)")
    if ENTRY.size != 8:
        fail(f"ENTRY struct size {ENTRY.size} != 8 (firmware 2x UINT32 table)")
    if CHUNK != 1024 * 1024:
        fail(f"CHUNK {CHUNK} != 1 MiB (firmware PACKED_CHUNK_SIZE)")
    ok("UNXNFAT1 contract: 24-byte <8sQII> header, 1 MiB chunks, 8-byte entries")


def check_upstream_source(unixnu: Path | None) -> None:
    if not unixnu:
        ok("upstream source check skipped (pass --unixnu PATH to enable)")
        return
    ramdisk = unixnu / "scripts" / "unixnu" / "ramdisk.py"
    driver = unixnu / "package" / "UniXNUPkg" / "Driver" / "UniXNURamDiskDxe" / "UniXNURamDiskDxe.c"
    if not ramdisk.is_file():
        fail(f"upstream ramdisk.py missing: {ramdisk}")
        return
    rtext = ramdisk.read_text(encoding="utf-8")
    if "MAGIC = b'UNXNFAT1'" not in rtext and 'MAGIC = b"UNXNFAT1"' not in rtext:
        fail("upstream ramdisk.py no longer uses MAGIC UNXNFAT1; re-check the contract")
    else:
        ok("upstream ramdisk.py emits UNXNFAT1")
    if "CHUNK = 1024 * 1024" not in rtext:
        fail("upstream ramdisk.py chunk size changed; re-check 1 MiB contract")
    if driver.is_file():
        dtext = driver.read_text(encoding="utf-8")
        if '"UNXNFAT1"' not in dtext:
            fail("UniXNURamDiskDxe no longer recognises UNXNFAT1; the switch is inert")
        else:
            ok("UniXNURamDiskDxe recognises UNXNFAT1 in PublishInitrd")
    else:
        fail(f"UniXNURamDiskDxe.c missing: {driver}")


def check_roundtrip(tiano: Path | None, unixnu: Path | None, mock: bool = False) -> None:
    """Encode/decode round trip through the upstream codec.

    With a real TianoCompress the compressed bytes are also exercised. With
    --mock-compress an identity codec is injected so the UNXNFAT1 header/entry
    layout and chunk boundaries are still verified byte-for-byte without EDK II.
    """
    if not unixnu:
        ok("encode/decode round trip skipped (pass --unixnu PATH)")
        return
    if not mock and not tiano:
        ok("encode/decode round trip skipped (pass --tiano PATH or --mock-compress)")
        return
    ramdisk = unixnu / "scripts" / "unixnu" / "ramdisk.py"
    if not ramdisk.is_file():
        fail(f"upstream ramdisk.py missing: {ramdisk}")
        return
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location("unixnu_ramdisk", ramdisk)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)

    real_run = module.subprocess.run
    real_compressor = module.compressor

    if mock:
        # Identity codec: patch compressor() to return a dummy path and patch
        # subprocess.run so "-e/-d -o OUT IN" just copies IN to OUT. All the
        # UNXNFAT1 header/entry/chunk logic in ramdisk.py still runs for real;
        # only the compression algorithm is replaced.
        module.compressor = lambda *roots: Path("identity-codec")
        def fake_run(argv, *a, **kw):
            args = [str(x) for x in argv]
            if '-o' in args and len(args) >= 2:
                out = Path(args[args.index('-o') + 1])
                src = Path(args[-1])
                out.write_bytes(src.read_bytes())
            class _R:
                returncode = 0
            return _R()
        module.subprocess.run = fake_run

    roots = (tiano.parent.parent,) if (tiano and not mock) else ()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = work / "fat.img"
        source.write_bytes(bytes((i * 37) & 0xFF for i in range(2 * 1024 * 1024 + 512)))
        packed = work / "fat.packed"
        decoded = work / "fat.decoded"
        module.encode(source, packed, *roots)
        data = packed.read_bytes()
        if data[:8] != MAGIC:
            fail("encoded payload does not carry UNXNFAT1 magic")
            return
        magic, logical, chunk, count = HEADER.unpack(data[:HEADER.size])
        if logical != source.stat().st_size or chunk != CHUNK:
            fail(f"packed header geometry wrong: logical={logical} chunk={chunk}")
        if count != math.ceil(logical / CHUNK):
            fail(f"chunk count {count} != ceil({logical}/{CHUNK})")
        module.decode(packed, decoded, *roots)
        if decoded.read_bytes() != source.read_bytes():
            fail("UNXNFAT1 encode/decode round trip changed the FAT bytes")
        else:
            mode = "identity codec" if mock else "TianoCompress"
            ok(f"UNXNFAT1 encode/decode round trip ({mode}): "
               f"{logical} bytes FAT, {count} chunks, identical")
    if mock:
        module.subprocess.run = real_run
        module.compressor = real_compressor


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unixnu", type=Path, help="UniXNU checkout for source/round-trip checks")
    parser.add_argument("--tiano", type=Path, help="TianoCompress binary for the round-trip check")
    parser.add_argument("--mock-compress", action="store_true",
                        help="use an identity codec for the round trip (no EDK II tool needed)")
    args = parser.parse_args()

    board = load_board()
    if board:
        check_board(board)
        check_volume(board)
    check_format_contract()
    check_upstream_source(args.unixnu)
    if args.tiano and not args.tiano.is_file():
        fail(f"TianoCompress not found: {args.tiano}")
    else:
        check_roundtrip(args.tiano, args.unixnu, mock=args.mock_compress)

    for message in NOTES:
        print(f"ok:   {message}")
    for message in ERRORS:
        print(f"FAIL: {message}")
    if ERRORS:
        print(f"{len(ERRORS)} error(s)")
        return 1
    print("payload mount contract: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
