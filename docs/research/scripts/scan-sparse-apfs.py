#!/usr/bin/env python3
"""Scan an Android sparse image for APFS volume superblocks (APSB).

Streams raw/fill chunks, checks each 4096-byte block for APSB at offset 32,
and prints the volume UUID (offset 240) and any printable volume name.
Read-only; no temp copy of the whole image.
"""
import struct
import sys
import uuid
from pathlib import Path

SPARSE_MAGIC = 0xED26FF3A


def scan(path):
    size = Path(path).stat().st_size
    found = {}
    with open(path, 'rb') as f:
        header = f.read(28)
        (magic, major, minor, file_hdr, chunk_hdr, blk, total_blks,
         total_chunks, checksum) = struct.unpack('<IHHHHIIII', header)
        if magic != SPARSE_MAGIC:
            raise SystemExit(f'{path}: not an Android sparse image')
        print(f'{path}: {size} bytes, blk={blk}, total_blks={total_blks}, '
              f'chunks={total_chunks}')
        f.seek(file_hdr)
        lba = 0
        for index in range(total_chunks):
            raw = f.read(chunk_hdr)
            if len(raw) != chunk_hdr:
                raise SystemExit('truncated chunk header')
            ctype, _, chunk_blocks, total_sz = struct.unpack('<HHII', raw)
            payload_sz = total_sz - chunk_hdr
            if ctype == 0xCAC1:  # raw
                at = 0
                while at < payload_sz:
                    piece = f.read(min(payload_sz - at, 64 << 20))
                    if not piece:
                        raise SystemExit('truncated raw chunk')
                    for off in range(0, len(piece) - 4096 + 1, 4096):
                        block = piece[off:off + 4096]
                        if block[32:36] == b'APSB':
                            ident = str(uuid.UUID(bytes=bytes(block[240:256]))).upper()
                            name = block[720:976].split(b'\0')[0]
                            try:
                                label = name.decode('utf-8')
                            except UnicodeDecodeError:
                                label = name.hex()
                            found.setdefault(ident, set()).add(label)
                    at += len(piece)
                lba += chunk_blocks
            elif ctype == 0xCAC2:  # fill
                f.seek(payload_sz, 1)
                lba += chunk_blocks
            elif ctype == 0xCAC3:  # don't care
                lba += chunk_blocks
            elif ctype == 0xCAC4:  # crc32
                f.seek(payload_sz, 1)
            else:
                raise SystemExit(f'unknown chunk type 0x{ctype:x}')
    print(f'APFS volumes: {len(found)}')
    for ident, labels in sorted(found.items()):
        print(f'  {ident}  {sorted(labels)}')


if __name__ == '__main__':
    scan(sys.argv[1])
