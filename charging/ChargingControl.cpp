// SPDX-License-Identifier: Apache-2.0
//
// vendor.lineage.health IChargingControl for the SM-T510, served from system_ext because the
// reviewed vendor image stays unchanged. TOGGLE | BYPASS on the sec_battery charge hold node
// (see ChargeHold.h): while charging is disabled the charger keeps powering the tablet. Only
// IChargingControl is registered; deadline, limit and fast charge are not supported.

#include "ChargeHold.h"

#include <aidl/vendor/lineage/health/BnChargingControl.h>
#include <aidl/vendor/lineage/health/ChargingControlSupportedMode.h>
#include <android-base/file.h>
#include <android-base/logging.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>

#include <cerrno>
#include <cstring>
#include <string>

namespace {

using ::aidl::vendor::lineage::health::BnChargingControl;
using ::aidl::vendor::lineage::health::ChargingControlSupportedMode;
using ::aidl::vendor::lineage::health::ChargingLimitInfo;
using namespace ::gta3xlwifi::charging;

ndk::ScopedAStatus Unsupported() {
    return ndk::ScopedAStatus::fromExceptionCode(EX_UNSUPPORTED_OPERATION);
}

class ChargingControl : public BnChargingControl {
  public:
    ndk::ScopedAStatus getChargingEnabled(bool* _aidl_return) override {
        std::string content;
        if (!android::base::ReadFileToString(kChargeHoldNode, &content, true)) {
            PLOG(ERROR) << "Failed to read " << kChargeHoldNode;
            return ndk::ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        }
        const auto enabled = ParseChargingEnabled(content);
        if (!enabled) {
            LOG(ERROR) << "Unknown charge hold value " << content;
            return ndk::ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        }
        *_aidl_return = *enabled;
        return ndk::ScopedAStatus::ok();
    }

    ndk::ScopedAStatus setChargingEnabled(bool enabled) override {
        if (!android::base::WriteStringToFile(ChargingEnabledValue(enabled), kChargeHoldNode, true)) {
            PLOG(ERROR) << "Failed to write " << kChargeHoldNode;
            return Unsupported();
        }
        LOG(INFO) << "charging " << (enabled ? "enabled" : "held (bypass)");
        return ndk::ScopedAStatus::ok();
    }

    ndk::ScopedAStatus getSupportedMode(int* _aidl_return) override {
        *_aidl_return = static_cast<int>(ChargingControlSupportedMode::TOGGLE) |
                        static_cast<int>(ChargingControlSupportedMode::BYPASS);
        return ndk::ScopedAStatus::ok();
    }

    ndk::ScopedAStatus setChargingDeadline(int64_t) override { return Unsupported(); }
    ndk::ScopedAStatus getChargingDeadline(int64_t*) override { return Unsupported(); }
    ndk::ScopedAStatus getChargingLimit(ChargingLimitInfo*) override { return Unsupported(); }
    ndk::ScopedAStatus setChargingLimit(const ChargingLimitInfo&) override { return Unsupported(); }

    binder_status_t dump(int fd, const char**, uint32_t) override {
        bool enabled = false;
        const bool ok = getChargingEnabled(&enabled).isOk();
        dprintf(fd, "Charging control node: %s\n", kChargeHoldNode);
        dprintf(fd, "Charging enabled: %s\n", ok ? (enabled ? "true" : "false") : "unknown");
        dprintf(fd, "Charging control supported mode: TOGGLE|BYPASS\n");
        return STATUS_OK;
    }
};

}  // namespace

int main() {
    ABinderProcess_setThreadPoolMaxThreadCount(0);
    auto control = ndk::SharedRefBase::make<ChargingControl>();
    const std::string instance = std::string(ChargingControl::descriptor) + "/default";
    binder_status_t status = AServiceManager_addService(control->asBinder().get(), instance.c_str());
    CHECK_EQ(status, STATUS_OK);
    ABinderProcess_joinThreadPool();
    return EXIT_FAILURE;  // should not reach
}
