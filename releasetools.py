# SPDX-License-Identifier: Apache-2.0
"""Strict non-A/B Android 17 test OTA preflight; never alter recovery or userdata."""
import hashlib
import os
import sparse_img
import re
import struct
import common

_VENDOR_SHA256 = "4091b26f25034310fd76111c38751fab07f660289e7c5fe59bbd3eb6eb274aff"
_VENDOR_BYTES = 343932928
_VENDOR_MOUNT_GUARD = b'#!/sbin/sh\n[ -r /proc/mounts ] || exit 2\nseen=0\nwhile read source mountpoint rest; do\n    seen=1\n    case "$mountpoint" in /vendor|/vendor/*) exit 1 ;; esac\ndone < /proc/mounts\n[ "$seen" = 1 ] || exit 2\nexit 0\n'

_ADDON_GUARD = b'#!/sbin/sh\n# addon.d v3 scripts make backuptool mount /vendor read-write unless /vendor is\n# already a mount point (blockdev --setro does not stop that on this kernel).\n# protect: mount vendor read-only at /vendor first; refuse when a pre-v3 script\n# sorts before a v3 script in /tmp/addon.d (backuptool would lazily unmount it\n# and the next v3 script would mount vendor read-write).\n# release: vendor and product must not stay mounted.\nv=/dev/block/platform/13500000.dwmmc0/by-name/vendor\n[ -b "$v" ] && [ -r /proc/mounts ] || exit 2\nmounted() {\n    while read source mountpoint rest; do\n        case "$mountpoint" in "$1"|"$1"/*) return 0 ;; esac\n    done < /proc/mounts\n    return 1\n}\ncase "$1" in\nprotect)\n    if [ -d /tmp/addon.d ]; then\n        older=0\n        for f in $(find /tmp/addon.d/ -name \'*.sh\' | sort -n); do\n            ver=$(grep "^# ADDOND_VERSION=" "$f" | cut -d= -f2)\n            [ -z "$ver" ] && ver=1\n            if [ "$ver" -ge 3 ]; then [ $older = 0 ] || exit 1; else older=1; fi\n        done\n    fi\n    mounted /vendor && exit 1\n    mkdir -p /vendor && mount -t ext4 -o ro "$v" /vendor || exit 1\n    grep -q " /vendor ext4 ro[ ,]" /proc/mounts || exit 1 ;;\nrelease)\n    if mounted /vendor; then umount /vendor || exit 1; fi\n    mounted /vendor && exit 1\n    mounted /product && exit 1 ;;\n*) exit 2 ;;\nesac\nexit 0\n'
_VENDOR_QUIESCE = b'#!/sbin/sh\n# TWRP runs its FBE helper daemons from the read-only /vendor mount. Stop the\n# services the manual sideload preflight stops, then unmount vendor (no lazy\n# unmount). The OTA\'s vendor-unmounted guard decides afterwards.\nfor s in keystore2 recovery-gatekeeper recovery-keymaster recovery-mobicore recovery-crypto-props; do\n    /system/bin/stop "$s"\ndone\ni=0\nwhile [ $i -lt 10 ]; do\n    busy=0\n    while read source mountpoint rest; do\n        case "$mountpoint" in /vendor|/vendor/*) busy=1 ;; esac\n    done < /proc/mounts\n    [ $busy = 0 ] && exit 0\n    /system/bin/umount /vendor\n    /system/bin/sleep 1\n    i=$((i + 1))\ndone\nexit 1\n'
_PRODUCT_LINK = b'#!/sbin/sh\n# backuptool.sh reads ro.lineage.version from /product/etc/build.prop unless\n# /product is a symlink. Product lives in system; point TWRP\'s empty /product\n# directory at backuptool\'s own system mount (rootfs RAM only).\nif [ -d /mnt/system ]; then target=/mnt/system/system/product\nelif [ -d /system_root ]; then target=/system_root/system/product\nelse exit 2; fi\nif [ -L /product ]; then\n    [ "$(readlink /product)" = "$target" ] && exit 0\n    exit 1\nfi\n[ -d /product ] || exit 1\nwhile read source mountpoint rest; do\n    case "$mountpoint" in /product|/product/*) exit 1 ;; esac\ndone < /proc/mounts\nrmdir /product && ln -s "$target" /product && [ "$(readlink /product)" = "$target" ]\n'
_SYSTEM_PARTUUID_CHECK = b'#!/sbin/sh\n# Read-only. Samsung\'s bootloader passes root=PARTUUID=<GUID> on the kernel\n# command line, in recovery too. GSI repartition scripts can leave the system\n# partition with another GPT unique GUID; stock and this ROM then cannot mount\n# root. Exit 1 only on a proven mismatch. If the GUID cannot be determined, log\n# that and exit 0, so a readable but unusual table never blocks an update.\n# $1 is a path prefix for host tests; the installer passes nothing.\nset -f\nunknown() { echo "system PARTUUID check skipped: $1"; exit 0; }\nwant=\nfor word in $(cat "$1/proc/cmdline" 2>/dev/null); do\n    # The kernel uses the last root= argument.\n    case "$word" in root=*) want=${word#root=} ;; esac\ndone\ncase "$want" in\nPARTUUID=????????-????-????-????-????????????) want=$(echo "${want#PARTUUID=}" | tr a-f A-F) ;;\n*) unknown "no root=PARTUUID= from the bootloader" ;;\nesac\nnode=$(readlink -f "$1/dev/block/platform/13500000.dwmmc0/by-name/system" 2>/dev/null)\nnumber=${node##*/mmcblk0p}\ncase "$number" in \'\'|*[!0-9]*) unknown "system is not an mmcblk0 partition" ;; esac\n[ "$number" -ge 1 ] && [ "$number" -le 128 ] || unknown "partition number $number"\ndisk=${node%p*}\nhex() { dd if="$disk" bs=128 skip="$1" count=1 2>/dev/null | od -An -v -tx1 | tr -d \' \\n\' | tr a-f A-F; }\n# GPT header at LBA 1: signature, entries at LBA 2, 128-byte entries.\nheader=$(hex 4)\n[ ${#header} = 256 ] && [ "${header:0:16}" = 4546492050415254 ] || unknown "no GPT header"\n[ "${header:144:16}" = 0200000000000000 ] && [ "${header:168:8}" = 80000000 ] || unknown "unusual GPT geometry"\nentry=$(hex $((number + 7)))\n# The entry must be named exactly "system" (UTF-16LE).\n[ ${#entry} = 256 ] && [ "${entry:112:28}" = 730079007300740065006D000000 ] || unknown "GPT entry $number is not system"\ng=${entry:32:32}\nhave=${g:6:2}${g:4:2}${g:2:2}${g:0:2}-${g:10:2}${g:8:2}-${g:14:2}${g:12:2}-${g:16:4}-${g:20:12}\necho "system partition $number PARTUUID $have, bootloader expects $want"\n[ "$have" = "$want" ]\n'
_SYSTEM_DEVICE = "/dev/block/platform/13500000.dwmmc0/by-name/system"
_BACKUPTOOL = 'run_program("/tmp/install/bin/backuptool.sh", "%s", "' + _SYSTEM_DEVICE + '", "ext4");'

_BIN = "gta3xlwifi_recovery_header_sync"
_TMP = "/tmp/" + _BIN
_STATUS = "/tmp/gta3xlwifi-recovery-header.status"

# Fixed boot image patch level (BoardConfig.mk BOOT_SECURITY_PATCH). Samsung's
# keymaster binds key blobs to the boot header level, and the installed TWRP
# header carries the same word; the system level may advance independently.
_BOOT_SECURITY_PATCH = "2026-11-01"


def _target(info):
    archive = getattr(info, "target_zip", None) or info.input_zip
    boot = archive.read("IMAGES/boot.img")
    if (boot[:8] != b"ANDROID!" or len(boot) < 2048 or
            struct.unpack_from("<I", boot, 40)[0] != 1 or
            boot[48:64].rstrip(b"\0") != b"SRPSA25A005KU"):
        raise ValueError("Unexpected SM-T510 boot image")
    props = dict(line.split("=", 1) for line in archive.read("SYSTEM/build.prop").decode().splitlines()
                 if "=" in line and not line.startswith("#"))
    release = props["ro.build.version.release"]
    patch = props["ro.build.version.security_patch"]
    level = r"20\d\d-(0[1-9]|1[0-2])-\d\d"
    if (release not in ("17", "17.0", "17.0.0") or not re.fullmatch(level, patch) or
            not re.fullmatch(level, _BOOT_SECURITY_PATCH)):
        raise ValueError("This test package requires Android 17 target metadata")
    if patch[:7] < _BOOT_SECURITY_PATCH[:7]:
        raise ValueError("System patch level is older than the fixed boot patch level")
    year, month, _ = map(int, _BOOT_SECURITY_PATCH.split("-"))
    if not 2020 <= year <= 2127:
        raise ValueError("Patch year is outside the supported boot-header range")
    expected = (17 << 25) | ((year - 2000) << 4) | month
    if struct.unpack_from("<I", boot, 44)[0] != expected:
        raise ValueError("Boot header differs from the fixed boot-image Keymaster patch level")
    kernel_bytes = struct.unpack_from("<I", boot, 8)[0]
    if (kernel_bytes <= 0 or kernel_bytes > len(boot) - 2048 or
            hashlib.sha256(boot[2048:2048 + kernel_bytes]).hexdigest() !=
            "53dffcbd2edff8b227ade852efe329fd642b87bf597654a1caa9272a01f8dd1f"):
        raise ValueError("Test OTA kernel differs from the audited private networking kernel")
    binary = archive.read("SYSTEM/bin/" + _BIN)
    if binary[:5] != b"\x7fELF\x01" or struct.unpack_from("<H", binary, 18)[0] != 40:
        raise ValueError("Recovery synchronization helper must be ARM32 ELF")
    return binary, "0x%08x" % expected


def _begin(info):
    binary, word = _target(info)
    common.ZipWriteStr(info.output_zip, "recovery-header-sync", binary)
    info.script.AppendExtra('package_extract_file("recovery-header-sync", "%s");' % _TMP)
    info.script.AppendExtra('set_metadata("%s", "uid", 0, "gid", 0, "mode", 0755);' % _TMP)
    info.script.AppendExtra('assert(run_program("%s", "--preflight", "%s") == "0" || '
                            'abort("Recovery identity or OS/SPL preflight failed. Installation stopped before image writes."));' % (_TMP, word))
    # The kernel mounts root by the PARTUUID the bootloader passes. A GSI
    # repartition can leave system with another GUID; the ROM could not boot.
    common.ZipWriteStr(info.output_zip, "system-partuuid-check.sh", _SYSTEM_PARTUUID_CHECK)
    info.script.AppendExtra('package_extract_file("system-partuuid-check.sh", "/tmp/system-partuuid-check.sh");')
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/system-partuuid-check.sh") == "0" || '
                            'abort("Modified partition table (GSI layout?): the bootloader cannot find the system partition, so no ROM based on '
                            'the stock layout can boot. Flash full stock firmware with Odin first, see INSTALL.md. '
                            'Installation stopped before image writes."));')
    # TWRP mounts vendor read-only at boot and runs its FBE helper daemons from it.
    # An Updater install runs unattended: stop exactly the services the manual
    # sideload preflight stops and unmount vendor. Not trusted: the
    # vendor-unmounted guard below must still pass.
    common.ZipWriteStr(info.output_zip, "recovery-vendor-quiesce.sh", _VENDOR_QUIESCE)
    info.script.AppendExtra('package_extract_file("recovery-vendor-quiesce.sh", "/tmp/recovery-vendor-quiesce.sh");')
    info.script.AppendExtra('run_program("/sbin/sh", "/tmp/recovery-vendor-quiesce.sh");')
    # backuptool needs /product -> system/product (product folded into system).
    common.ZipWriteStr(info.output_zip, "recovery-product-link.sh", _PRODUCT_LINK)
    info.script.AppendExtra('package_extract_file("recovery-product-link.sh", "/tmp/recovery-product-link.sh");')
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/recovery-product-link.sh") == "0" || '
                            'abort("Cannot link /product to system/product for the addon.d backup. Installation stopped before image writes."));')
    # TWRP uses vendor for decryption. Refuse all image writes while mounted.
    # Stop its crypto services after unlocking data, then unmount before install.
    # AOSP updater cannot resolve this TWRP's vendor fstab volume.
    # Require the real mount table to be clear; never weaken the pre-write gate.
    common.ZipWriteStr(info.output_zip, "vendor-unmounted-check.sh", _VENDOR_MOUNT_GUARD)
    info.script.AppendExtra('package_extract_file("vendor-unmounted-check.sh", "/tmp/vendor-unmounted-check.sh");')
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/vendor-unmounted-check.sh") == "0" || '
                            'abort("Vendor is mounted or its state cannot be verified. Stop recovery crypto services and unmount vendor."));')
    # LineageOS addon.d backup (GApps survival) after both guards, with vendor and
    # the unused product partition read-only; vendor must be unmounted again
    # before any image write.
    common.ZipWriteStr(info.output_zip, "addon-vendor-guard.sh", _ADDON_GUARD)
    info.script.AppendExtra('package_extract_file("addon-vendor-guard.sh", "/tmp/addon-vendor-guard.sh");')
    info.script.AppendExtra('package_extract_dir("install", "/tmp/install");')
    info.script.AppendExtra('set_metadata_recursive("/tmp/install", "uid", 0, "gid", 0, "dmode", 0755, "fmode", 0644);')
    info.script.AppendExtra('set_metadata_recursive("/tmp/install/bin", "uid", 0, "gid", 0, "dmode", 0755, "fmode", 0755);')
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/addon-vendor-guard.sh", "protect") == "0" || '
                            'abort("Cannot write-protect vendor/product for the addon.d backup. Installation stopped before image writes."));')
    info.script.AppendExtra(_BACKUPTOOL % "backup")
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/addon-vendor-guard.sh", "release") == "0" || '
                            'abort("Vendor or product is still mounted after the addon.d backup. Installation stopped before image writes."));')
    info.script.AppendExtra('assert(run_program("/sbin/sh", "/tmp/vendor-unmounted-check.sh") == "0" || '
                            'abort("Vendor is mounted after the addon.d backup. Installation stopped before image writes."));')


def _end(info):
    _, word = _target(info)
    # addon.d restore after all image writes; skipped if write protection is
    # unavailable (images are already complete).
    info.script.AppendExtra('if run_program("/sbin/sh", "/tmp/addon-vendor-guard.sh", "protect") == "0" then')
    info.script.AppendExtra(_BACKUPTOOL % "restore")
    info.script.AppendExtra('run_program("/sbin/sh", "/tmp/addon-vendor-guard.sh", "release");')
    info.script.AppendExtra('else ui_print("Vendor/product write protection unavailable: addon.d restore skipped."); endif;')
    info.script.AppendExtra('assert(run_program("%s", "--preflight", "%s") == "0" || '
                            'abort("Read-only recovery recheck failed."));' % (_TMP, word))
    info.script.AppendExtra('ui_print("Recovery remains unchanged. Android 17 FBE must be tested separately.");')


FullOTA_InstallBegin = _begin
FullOTA_InstallEnd = _end
IncrementalOTA_InstallBegin = _begin
IncrementalOTA_InstallEnd = _end


def _hybrid_vendor(archive, directory):
    data = archive.read("IMAGES/vendor.img")
    if hashlib.sha256(data).hexdigest() != _VENDOR_SHA256:
        raise ValueError("Hybrid vendor differs from the reviewed image")
    image = sparse_img.SparseImage(os.path.join(directory, "IMAGES", "vendor.img"),
                                  clobbered_blocks="0")
    if image.blocksize * image.total_blocks != _VENDOR_BYTES:
        raise ValueError("Hybrid vendor exceeds the physical vendor layout")
    return image


def FullOTA_GetBlockDifferences(info):
    # Prebuilt vendor is absent from VENDOR/ in target-files, so generic OTA
    # generation skips it. Explicitly include a standard block-image update.
    image = _hybrid_vendor(info.input_zip, info.input_tmp)
    return [common.BlockDifference("vendor", image, src=None)]


def IncrementalOTA_GetBlockDifferences(info):
    target = _hybrid_vendor(info.target_zip, info.target_tmp)
    source = sparse_img.SparseImage(os.path.join(info.source_tmp, "IMAGES", "vendor.img"),
                                   clobbered_blocks="0")
    if source.blocksize * source.total_blocks != _VENDOR_BYTES:
        raise ValueError("Source vendor has an incompatible physical layout")
    return [common.BlockDifference("vendor", target, src=source, check_first_block=True,
                                   version=4, disable_imgdiff=True)]
