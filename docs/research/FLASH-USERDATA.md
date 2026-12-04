# Flashing the iOS 27 userdata root image (owner-run)

Date: 2026-11-14. Image: `build/userdata-root.img`
(16,247,685,120 bytes, sha256
`b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`).

## Warning

`fastboot flash userdata` writes over the start of cupid's `userdata`
partition, which currently holds the Android/PixelOS `/data`. Everything in
Android user storage is destroyed. Back up anything needed before flashing.
The write is ~15.13 GiB; the partition itself reports ~222.6 GiB.

## What the image contains

- 4 KiB `SHNGROOT` manifest at the partition start (version 1, 2 windows,
  image_bytes = 16,247,685,120);
- `OS` window at +1 MiB, 10,223,616,000 bytes, sha256
  `4b8719fe44a2b80cba9e108ebcec91b6b8a03a3c3ffe353befce3b100f2e6f25`;
- `SystemOS` window at +10,224,664,576, 6,023,020,544 bytes, sha256
  `f6d10101770604271c332d27290a48558ceb34f041c4020aae07ee6ca80dbb1b`.

Both hashes match the `[root]` pins in the iOS 27 profile.

## Commands

From the directory that holds the image (owner runs every `fastboot`
command; the agent never does). `fastboot 37` died with `std::bad_alloc`
on the 16 GiB raw image, so the staged image is the verified **Android
sparse** conversion (`userdata-root.sparse.img`); it reconstructs to the
same sha256 as the raw image:

```bat
cd C:\platform-tools
fastboot devices
fastboot -S 64M flash userdata "%USERPROFILE%\Downloads\cupid-unixnu\userdata-root.sparse.img"
fastboot reboot bootloader
fastboot boot boot-v4-ios27-ufsroot.img
```

If the bootloader rejects the 64 MiB chunks, retry with `-S 16M`.

The boot image for this step is build `43595399579` (`6ea9884`), staged as
`boot-v4-ios27-ufsroot.img` (186,044,416 bytes, sha256
`5088a9596abf8c2221b85d7c1778153083b70ea59e5a4159a14a4f61f084d6b7`) in
`%USERPROFILE%\Downloads\cupid-unixnu\`. The userdata image is staged in
the same directory as `userdata-root.sparse.img` (15,253,001,052 bytes,
sha256 `ebd47808cc330df7375626b059f50ddd7607c4a7b195f104d7f630a6eed59c8e`),
which expands to the 16,247,685,120-byte raw image (sha256
`b6de43820402dc3919f5b9dc08b0fbf5c836d64af23acbcdbc335eeffd64eb43`).
After the flash, delete the sparse image from Windows to reclaim ~14 GiB.

`fastboot boot` loads the kernel into RAM; nothing else is flashed. Keep the
image and the phone's battery above ~50%.

## Expected boot log

After the flash the UFS driver should log the GPT and then the manifest:

```
NativeUfs: root ... userdata first=... last=...
SourceStorage: UFS started through public IOStorageFamily interface
```

and the kernel should continue past `IOFindBSDRoot` instead of panicking
with `Failed to mount root device`. The APFS mount should show the OS volume
`E3F4AED0-4454-4D5B-833C-E27E99C4F67B` and SystemOS
`8B599D21-9ABD-4050-8BA2-C61349890BED`.

Before the flash, the same image panics with a manifest refusal
(`SourceStorage: UFS start failed (root step 3: root manifest rejected)`),
which is expected: the Android userdata has no `SHNGROOT` manifest.

## If the image must be rebuilt

The image comes from the macOS-only `userdata.yml` workflow
(`./unixnu userdata --os ios-27.0.1-24A446`). Download the
`cupid-userdata-aa` and `cupid-userdata-ab` artifacts in order, concatenate
them, and check the sha256 above before flashing.

## If the OS volume does not appear

Keep the phone's panic screen photo: the message names the failure step.
Useful next diagnostics (same kernel, different boot args in `board.toml
[payload] kernel_args`, rebuild):

- `native-ufs-diagnostics=1` makes NativeUfs keep the detailed root
  diagnostics text (`native_ufs_progress_text`) ready for the panic screen.
- `native-ufs-probe=12` starts the root windows and then panics with an
  IOMedia report (class, BSD name, size, UUID) so a missing APFS volume is
  visible.
- `log=1` starts the UFS log writer; it needs the reserved log window in the
  manifest, so only use it after the root image is flashed.

The first post-flash boot should show, in order:

1. `SourceStorage: UFS started through public IOStorageFamily interface`
2. `NativeUfs: published SystemOS` / `NativeUfs: published OS`
3. APFS volume media (no explicit line from XNU) and the root mount leaving
   `IOFindBSDRoot`.

If step 2 is missing, the manifest rejected the image (status in the panic
message); if step 2 happens but the root mount still panics, the APFS kext is
not matching the window media and the probe=12 report is the next input.
