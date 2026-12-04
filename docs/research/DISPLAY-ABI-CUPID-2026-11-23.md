# Cupid display ABI fixture — derived 2026-11-23

The sheng 24A446 display fixture is pinned to the **iPad17,3** kernelcache
(`38e6d9fa…`). Cupid uses the **iPhone17,2** 24A446 kernelcache
(`fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`), so the
iPad addresses cannot be reused.

## Inputs

- iPad 24A446 kernelcache: `.artifacts/ipsw-local-ipad/ipsw/24A446/kernelcache.decompressed`
  (sha256 `38e6d9fa5f789b8228f4617ef4c6d2a3fd8ab564abdc9b62920f1db53fc1780a`).
- Cupid 24A446 kernelcache: `.artifacts/ipsw-local/ipsw/24A446/kernelcache.decompressed`
  (sha256 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`).
- Reviewed iPad fixture: `upstream/UniXNU-sheng/scripts/legacy-display-24A446.json`.
- Matcher: `XnuPrelink` `fileset_match.py` / `fileset_shape.py` (shape + call
  graph; both kernelcaches are stripped, so no symbol lookup is possible).

## Result

- `com.apple.iokit.IOMobileGraphicsFamily`: 1154/1156 functions paired; all
  215 display-kext vtable slots mapped.
- `com.apple.iokit.IOSurface`: 1324/1330 functions paired; all eight
  `_native_legacy_surface_*` bindings mapped.
- `com.apple.kernel`: 16,509 functions paired; 133 of 156 inherited kernel
  slots mapped, and the remaining inherited slots are read directly from the
  cupid vtable.
- Cupid vtable raw address: **`0xfffffff0082d1ff0`**
  (same `__DATA_CONST` offset 0x58b0 as the iPad class; the kext binary is the
  same 24A446 build).
- All 379 vtable slots read via the top-level chained fixups. 376 diversities
  match the iPad fixture exactly; the 3 differences (slots 214, 216, 257) are
  the documented **pure-virtual caller diversities** (`0xb486`, `0xbd70`,
  `0x358b`), which the fixture keeps.
- 10/10 byte `checks` match at the cupid addresses.
- `collection_slide = 0`: cupid's native kernel keeps the iPhone kernelcache
  base (`__TEXT` `0xfffffff007004000`), so the original raw addresses are
  already native.

Saved: `port/UniXNU-cupid/scripts/legacy-display-cupid-24A446.json`
(31,962 bytes).

## What still has to be adapted for cupid

1. Copy/adapt `upstream/UniXNU-sheng/scripts/build-gop-legacy-display-27.py`:
   - point `ABI_PATH` at `legacy-display-cupid-24A446.json`;
   - replace the hardcoded iPad display-kext `family` range with cupid's
     `__TEXT_EXEC` range `0xfffffff00a1778f0..0xfffffff00a19ab20`;
   - drop the sheng-only board drivers (ADSP/IPC/FAT/battery, HID/USB) or
     select only the display pieces.
2. Add `GopFramebuffer` and the display archive recipe to the cupid board;
   enable `CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y` and the `offline-legacy-*` /
   `offline-mobile-graphics-*` arguments.
3. First frame without GPU: publish an empty `IOAcceleratorES` (mondrian
   `0212`) so backboardd composes a software frame.
4. A730 GPU: zizhan `drivers/PongAdreno` (`PongAdrenoNativeGlue.cpp` +
   `submit/` NativeAdreno import) retargeted from SM8475 to cupid SM8450;
   `PongMetal` / metal2vulkan for the Metal plugin.

## Caveat

The fixture is derived from byte- and shape-identical kext code, not from a
cupid hardware boot. The first display boot must validate the owned vtable
(379 entries), the default-surface adapter and the panel timing.
