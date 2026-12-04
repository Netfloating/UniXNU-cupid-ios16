# Boot page evidence — launchd starts, signature accepted, pid 1 exits 0

Date: 2026-11-23. Image: `boot-v4-ios27-bootprogress.img` (186,040,320 bytes,
sha256 `c8af882e7cd811ff2a2d601f653ed56bfdd686b0b427e4e8692f63916cf57421`).

## Page text (photographed)

Yellow stage history, top to bottom:

```
load_init_program enter
pid=1 init exec load_machfile enter
pid=1 init exec load_machfile returned
pid=1 launchd exec process signature enter
pid=1 launchd exec process signature accepted
exit pid=1 init status=0 0ns code=0
```

Green top row (readable part): numbers, then `verified=0 fail=0`.

Grey bottom console tail begins:

```
boot version:
boot stage 2 version:
... IONVRAM ...
```

## Interpretation

- The kernel mounts the OS root, reaches `load_init_program`, execs
  `/sbin/launchd`, and **AMFI accepts the process signature**. The
  stack-shift/exec work is done.
- pid 1 then exits **cleanly** (`status=0`, `code=0`), not a panic and not a
  security refusal. That is launchd running without the SystemOS/dyld cache
  and Data environment it needs.
- The page has no `SystemOS mount` or `Data mount` stage: those code paths are
  compiled out by our defconfig.

## Direct reference

`marble-milacy` device record:

> The first tail-root boot mounted OS and reached load_init_program, then
> initproc failed with `Library not loaded: /usr/lib/libSystem.B.dylib` and
> `no dyld cache` because CONFIG_XNU_OWNER_CACHE_MOUNT and
> CONFIG_XNU_OWNER_UNION_SYSTEMOS were off.

`marble` also records the launchd exit 66 on `failed to get
boot-manifest-hash` until the ADT supplied a development 48-byte
`[adt.chosen]` value.

## Missing configs (sheng 27 defconfig)

```
CONFIG_XNU_NATIVE_RAM_BLOCK=y
CONFIG_XNU_OWNER_CACHE_MOUNT=y
CONFIG_XNU_OWNER_CACHE_STARTUP=y
CONFIG_XNU_OWNER_BOOT_MANIFEST=y
CONFIG_XNU_OWNER_DATA_MOUNT=y
CONFIG_XNU_OWNER_UNION_SYSTEMOS=y
CONFIG_XNU_OWNER_DATA_VOLUME_UUID="<cupid Data seed UUID>"
```

Our `cupid_ios27_defconfig` has only `OWNER_ROOT_AUDIT`/`OWNER_ROOT_TRUST`.

The profile `[root]` supply the volume UUIDs:

```
os_volume_uuid       = E3F4AED0-4454-4D5B-833C-E27E99C4F67B
systemos_volume_uuid = 8B599D21-9ABD-4050-8BA2-C61349890BED
```

`XNU_OWNER_CACHE_VOLUME_UUID` comes from `[root] systemos_volume_uuid` via
`kernel.py`; the SystemOS mount is the fix for the missing dyld cache.

## Next

1. Enable the owner cache/startup/boot-manifest/union/data configs.
2. Build a cupid Data seed (`data.dbr`) and set
   `CONFIG_XNU_OWNER_DATA_VOLUME_UUID` to its volume UUID; pass it to the
   payload (`--data-ramdisk` / `[build] data_ramdisk`).
3. Supply the development `boot-manifest-hash` in the ADT, like `marble`'s
   `SHA-384("MarbleBringup.BootSet.v1\\0")`, unless the sheng profile already
   provides one.
4. Rebuild, reflash the iOS userdata, boot, and expect the page to show
   `SystemOS mount returned` / `Data mount returned` before launchd's exec.

## 2026-11-23 17:10 — owner SystemOS panic

Photo `20261123_171058.jpg`:

```
offline owner SystemOS mount failed: 80 @kern_exec.c:9123
frames fffffff00b061694 fffffff00b02d1dc ...
pages=0x789e2 free=0x77311
```

`80` is `EAUTH`, returned by `native_owner_cache_prepare` before the
`mount()`. The likely gate is its `(vfs_flags(root_mount) & MNT_RDONLY)`
check: the unverified source root may be read-write. `native_verified_block_root_authorized`
already returns 1 in this build (`NATIVE_VERIFIED_BLOCK=0`).

Device patch `patches/unixnu/0004-owner-cache-diagnostic.patch`:

- drops only the `MNT_RDONLY` term for the unverified bring-up;
- adds `stage`, `status`, `mount status` and `device path` to the panic text.

Build `45225589748` (`d273e37`) stages the diagnostic image. If it still
panics, the message names the stage (0 root/device, 1 volume lookup,
2/3 mount) and the SystemOS device path.
