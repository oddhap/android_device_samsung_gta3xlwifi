# SPDX-License-Identifier: Apache-2.0
DEVICE_PATH := device/samsung/gta3xlwifi
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/private

# Mixed ARM64/ARM32 userspace, with retained ARM32 Samsung HAL services.
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_VARIANT := generic
TARGET_CPU_VARIANT_RUNTIME := cortex-a53
TARGET_2ND_ARCH := arm
TARGET_2ND_ARCH_VARIANT := armv8-a
TARGET_2ND_CPU_ABI := armeabi-v7a
TARGET_2ND_CPU_ABI2 := armeabi
TARGET_2ND_CPU_VARIANT := generic
TARGET_2ND_CPU_VARIANT_RUNTIME := cortex-a53

TARGET_BOARD_PLATFORM := universal7904
TARGET_SOC := exynos7904
TARGET_BOOTLOADER_BOARD_NAME := universal7904
BOARD_VENDOR := samsung
TARGET_NO_BOOTLOADER := true
TARGET_NO_RADIOIMAGE := true

# Initial Android integration uses our source-built kernel artifact. Its source,
# config, changes, and SHA-256 are recorded by tools/build-kernel-smoke.sh.
TARGET_KERNEL_ARCH := arm64
TARGET_KERNEL_CONFIG := exynos7885-gta3xlwifi_defconfig
BOARD_KERNEL_IMAGE_NAME := Image
TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/Image
# Keep the separately source-built, checksum-pinned bring-up kernel. Merely
# setting TARGET_PREBUILT_KERNEL does not prevent Lineage from rebuilding it
# when kernel sources are present. A 24.0 kernel rebuild is a separate task.
TARGET_FORCE_PREBUILT_KERNEL := true
BOARD_KERNEL_BASE := 0x10000000
BOARD_KERNEL_PAGESIZE := 2048
BOARD_BOOT_HEADER_VERSION := 1
BOARD_MKBOOTIMG_ARGS := --header_version 1 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 --tags_offset 0x00000100 --board SRPSA25A005KU
# Fixed boot image header OS patch level (Samsung TEE keymaster input). The
# installed TWRP header carries the same word (0x220001ab), so monthly
# security updates must not raise it; ro.build.version.security_patch keeps
# following the platform. Raising it is one-way for the FBE key blobs and
# needs a reviewed TWRP header change. Used by mkbootimg.mk/releasetools.py.
BOOT_SECURITY_PATCH := 2026-11-01
BOARD_KERNEL_CMDLINE := androidboot.hardware=exynos7904 androidboot.selinux=enforcing
BOARD_RECOVERY_MKBOOTIMG_ARGS := --header_version 1 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 --tags_offset 0x00000100 --board SRPSA25A005RU
BOARD_PREBUILT_DTBOIMAGE := $(DEVICE_PATH)/prebuilt/dtbo.img
BOARD_INCLUDE_RECOVERY_DTBO := true
BOARD_CUSTOM_BOOTIMG_MK := $(DEVICE_PATH)/mkbootimg.mk
# Preserve the custom images in target-files and recovery-from-boot generation.
# Otherwise releasetools recreates recovery.img and drops the Samsung trailer.
BOARD_CUSTOM_BOOTIMG := true

# Physical sizes read from this tablet; no dynamic partitions or A/B slots.
# Android 17 defaults to the A/B updater when this is unset.
AB_OTA_UPDATER := false
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
BOARD_BOOTIMAGE_PARTITION_SIZE := 33554432
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 47185920
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 3196059648
BOARD_VENDORIMAGE_PARTITION_SIZE := 343932928
BOARD_CACHEIMAGE_PARTITION_SIZE := 159383552
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_CACHEIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_FLASH_BLOCK_SIZE := 131072
TARGET_COPY_OUT_VENDOR := vendor
# No product image: the physical product partition is too small for the
# official MindTheGapps 17 ZIP. Product content lives in system (like
# system_ext); the partition itself is left untouched and unused.
TARGET_COPY_OUT_PRODUCT := system/product
BOARD_PREBUILT_VENDORIMAGE := $(DEVICE_PATH)/prebuilt/vendor.img

# Preserve stock vendor policy. Do not allow permissive domains or disable
# neverallow checks to make the build pass.
# Generated staging policy uses the framework version. The actual stock image
# carries version 30.0 itself; init selects its compatibility mapping at boot.
BOARD_VNDK_VERSION := current
DEVICE_MANIFEST_FILE := $(DEVICE_PATH)/configs/manifest.xml
DEVICE_MANIFEST_FILE += $(wildcard $(DEVICE_PATH)/configs/stock/etc/vintf/manifest/*.xml)
DEVICE_MATRIX_FILE := $(DEVICE_PATH)/configs/device_matrix.xml
DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE := $(DEVICE_PATH)/configs/framework_matrix.xml

BOARD_HAS_DOWNLOAD_MODE := true
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/rootdir/etc/recovery.fstab
TARGET_OTA_ASSERT_DEVICE := gta3xlwifi
TARGET_RELEASETOOLS_EXTENSIONS := $(DEVICE_PATH)
BOARD_AVB_ENABLE := false
TARGET_SCREEN_DENSITY := 240

# Select the kernel requirements for the framework's restored qtaguid path.
SOONG_CONFIG_NAMESPACES += gta3xlwifi
SOONG_CONFIG_gta3xlwifi += legacy_networking
SOONG_CONFIG_gta3xlwifi_legacy_networking := true

# Match the retained Make app overrides in Soong install/certificate metadata.
SOONG_CONFIG_gta3xlwifi += system_apps
SOONG_CONFIG_gta3xlwifi_system_apps := true

# Native PowerManager backend complements the unmodified stock Power HAL.
SOONG_CONFIG_gta3xlwifi += native_power
SOONG_CONFIG_gta3xlwifi_native_power := true

# Preserve stock Samsung ISO/UDF labels; avoid duplicate Lineage genfs rules.
BOARD_SEPOLICY_M4DEFS += gta3xlwifi_stock_removable_fs=true

# Real legacy v1 fscrypt keyring API; never disable userdata encryption.
SOONG_CONFIG_gta3xlwifi += legacy_fscrypt
SOONG_CONFIG_gta3xlwifi_legacy_fscrypt := true

# Explicit Samsung policy port: preserve current/vendor assertions and enforcing debug domains.
BOARD_SEPOLICY_M4DEFS += gta3xlwifi_strict_legacy_vendor=true

# Kernel-mounted read-only system root needs the real v1 cpuacct mountpoint.
# Init mounts cpuacct here and applies ownership to the mounted controller.
BOARD_ROOT_EXTRA_FOLDERS += acct

# Retained Samsung mapper/allocator 2.0 are genuine HALs in both ABIs.
# Select libui's existing legacy path; actual HAL loading remains mandatory.
$(call soong_config_set_bool,libui,legacy_gralloc,true)

# Immutable SAR root needs the real metadata bind-mount point.
BOARD_ROOT_EXTRA_FOLDERS += metadata
