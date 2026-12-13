# SPDX-License-Identifier: Apache-2.0
LOCAL_PATH := device/samsung/gta3xlwifi
DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay
# Manifest enablement must be compiled into TeleService, not deferred to RRO.
PRODUCT_ENFORCE_RRO_EXCLUDED_OVERLAYS += $(LOCAL_PATH)/overlay/packages/services/Telephony
$(call inherit-product, frameworks/native/build/phone-xhdpi-2048-dalvik-heap.mk)

PRODUCT_AAPT_CONFIG := normal
PRODUCT_AAPT_PREF_CONFIG := hdpi
TARGET_SCREEN_WIDTH := 1200
TARGET_SCREEN_HEIGHT := 1920
PRODUCT_ENFORCE_VINTF_MANIFEST := true
PRODUCT_USE_DYNAMIC_PARTITIONS := false
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_BUILD_SYSTEM_IMAGE := true
# Product is part of system (see BoardConfig.mk); no separate product image.
PRODUCT_BUILD_PRODUCT_IMAGE := false
PRODUCT_BUILD_VENDOR_IMAGE := false
PRODUCT_BUILD_RECOVERY_IMAGE := true

PRODUCT_PACKAGES += \
    charger \
    android.hardware.health-service.example_recovery

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/init.gta3xlwifi.charger.rc:$(TARGET_COPY_OUT_SYSTEM)/etc/init/init.gta3xlwifi.charger.rc \
    $(LOCAL_PATH)/configs/cgroups.gta3xlwifi.json:$(TARGET_COPY_OUT_SYSTEM)/etc/cgroups.gta3xlwifi.json \
    $(LOCAL_PATH)/configs/task_profiles.gta3xlwifi.json:$(TARGET_COPY_OUT_SYSTEM)/etc/task_profiles.gta3xlwifi.json \
    $(LOCAL_PATH)/rootdir/init.gta3xlwifi.crypto.rc:$(TARGET_COPY_OUT_SYSTEM)/etc/init/init.gta3xlwifi.crypto.rc \
    $(LOCAL_PATH)/rootdir/init.gta3xlwifi.power.rc:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/init/init.gta3xlwifi.power.rc \
    $(LOCAL_PATH)/rootdir/etc/fstab.exynos7904:$(TARGET_COPY_OUT_ROOT)/fstab.exynos7904 \
    $(LOCAL_PATH)/rootdir/init.exynos7904.rc:$(TARGET_COPY_OUT_ROOT)/init.exynos7904.rc \
    $(LOCAL_PATH)/rootdir/ueventd.exynos7904.rc:$(TARGET_COPY_OUT_ROOT)/ueventd.exynos7904.rc

PRODUCT_SYSTEM_PROPERTIES += \
    ro.sf.lcd_density=240 \
    ro.opengles.version=196610 \
    ro.hardware.egl=mali \
    ro.hardware.vulkan=universal7904 \
    ro.hardware.gralloc=exynos7904

# The legacy Mali EGL driver rejects partial damage updates on some app surfaces.
PRODUCT_SYSTEM_PROPERTIES += debug.hwui.use_partial_updates=false

# OTA index for the built-in LineageOS Updater (HTTPS without redirects).
# Published by integration/lineage-24.0/tools/publish-ota-release24.py.
PRODUCT_SYSTEM_PROPERTIES += \
    lineage.updater.uri=https://raw.githubusercontent.com/oddhap/android_build_samsung_gta3xlwifi/ota/{device}.json

PRODUCT_SYSTEM_DEFAULT_PROPERTIES += \
    ro.hardware=exynos7904 \
    ro.kernel.ebpf.supported=false

# VINTF metadata is registered in BoardConfig; stock vendor policy remains in
# the prebuilt vendor image and is checked separately against the new system.

PRODUCT_PACKAGES += framework_compatibility_matrix.gta3xlwifi.3.xml libaudiohal@4.0
PRODUCT_PACKAGES += gta3xlwifi_framework_legacy_sdk_manifest
PRODUCT_PACKAGES += gta3xlwifi_recovery_header_sync
# Static stage one precedes Android17 selinux_setup and second_stage.
PRODUCT_PACKAGES += gta3xlwifi_first_stage_init

# LineageOS Charging control on the kernel charge hold (system_ext; vendor unchanged).
PRODUCT_PACKAGES += vendor.lineage.health-service.gta3xlwifi

# Select the device-specific iptables/qtaguid implementation.
PRODUCT_SYSTEM_DEFAULT_PROPERTIES += ro.gta3xlwifi.legacy_networking=true

# Samsung's kernel supports usr/grp quota; project quota prevents /data mounting.
PRODUCT_SYSTEM_DEFAULT_PROPERTIES += ro.gta3xlwifi.ext4_project_quota=false

# Parse service overrides after vendor init, and remove the inapplicable IMS flag.
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/init.gta3xlwifi.compat.rc:$(TARGET_COPY_OUT_PRODUCT)/etc/init/init.gta3xlwifi.compat.rc \
    $(LOCAL_PATH)/configs/permissions.gta3xlwifi.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/permissions/permissions.gta3xlwifi.xml

# Legacy kernel has no blkio controller. The device I/O profiles retain the
# kernel's default I/O scheduling instead of attempting nonexistent groups.

# Make-based modules honor this override. Soong apps, JNI and companion
# permission modules are moved by the pinned GApps layout platform patches.
# Keep the fixed product partition available for the original ARM64 GApps ZIP.
PRODUCT_FORCE_PRODUCT_MODULES_TO_SYSTEM_PARTITION += \
    webview Backgrounds PhotoTable

# Declare the complete userspace ABI list ahead of Samsung's ARM32 ODM metadata.
PRODUCT_PRODUCT_PROPERTIES += \
    ro.product.product.cpu.abilist=arm64-v8a,armeabi-v7a,armeabi \
    ro.product.product.cpu.abilist64=arm64-v8a \
    ro.product.product.cpu.abilist32=armeabi-v7a,armeabi

# Android 13+ starts only the Bluetooth profiles enabled here. A2DP source and
# AVRCP target use the vendor HIDL 2.0 software datapath (btaudio shim). LE Audio
# has no HIDL 2.0 support and HFP has no SCO path in the shim, so both stay off.
PRODUCT_PRODUCT_PROPERTIES += \
    bluetooth.profile.a2dp.source.enabled=true \
    bluetooth.profile.avrcp.target.enabled=true \
    bluetooth.profile.bas.client.enabled=true \
    bluetooth.profile.gatt.enabled=true \
    bluetooth.profile.hid.host.enabled=true \
    bluetooth.profile.opp.enabled=true \
    bluetooth.profile.pan.nap.enabled=true \
    bluetooth.profile.pan.panu.enabled=true \
    bluetooth.profile.bap.broadcast.assist.enabled=false \
    bluetooth.profile.bap.broadcast.source.enabled=false \
    bluetooth.profile.bap.unicast.client.enabled=false \
    bluetooth.profile.bass.client.enabled=false \
    bluetooth.profile.ccp.server.enabled=false \
    bluetooth.profile.csip.set_coordinator.enabled=false \
    bluetooth.profile.hap.client.enabled=false \
    bluetooth.profile.hfp.ag.enabled=false \
    bluetooth.profile.mcp.server.enabled=false \
    bluetooth.profile.vcp.controller.enabled=false

# Samsung Android 11 vendor policy is version 30.0. Install the real generated
# compatibility maps; strict vendor policy/runtime approval remains separate.
PRODUCT_PACKAGES += \
    plat_30.0.cil \
    30.0.compat.cil \
    system_ext_30.0.cil \
    system_ext_30.0.compat.cil \
    product_30.0.cil

# Restore complete legacy HAL contracts dropped by the Android17 platform.
PRODUCT_PACKAGES += \
    framework_compatibility_matrix.gta3xlwifi.5.xml \
    framework_compatibility_matrix.gta3xlwifi.6.xml

# Keep real platform API/quarter metadata for native BPF helper consumers.
# This comments-only file declares no BPF loader actions or readiness property.
PRODUCT_COPY_FILES += $(LOCAL_PATH)/configs/netbpfload-version.rc:$(TARGET_COPY_OUT_SYSTEM)/etc/init/netbpfload.rc
