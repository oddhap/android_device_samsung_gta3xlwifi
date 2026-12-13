// SPDX-License-Identifier: Apache-2.0
#pragma once

// sec_battery charge hold node (CONFIG_CCIC_NOTIFIER branch of hmt_ta_charge).
// 1 = charging allowed. 0 = held: the charger powers the system and the battery rests
// (SEC_BAT_CHG_MODE_CHARGING_OFF, buck on). The kernel reports NOT_CHARGING while held,
// accepts 0 only with a charger cable, and clears the hold on cable detach and at boot.

#include <optional>
#include <string>
#include <string_view>

namespace gta3xlwifi::charging {

inline constexpr char kChargeHoldNode[] = "/sys/devices/platform/battery/power_supply/battery/hmt_ta_charge";

// The kernel show() prints "%d\n" with 0 or 1.
inline std::optional<bool> ParseChargingEnabled(std::string_view content) {
    while (!content.empty() && (content.back() == '\n' || content.back() == ' ')) {
        content.remove_suffix(1);
    }
    if (content == "1") return true;
    if (content == "0") return false;
    return std::nullopt;
}

inline std::string ChargingEnabledValue(bool enabled) {
    return enabled ? "1" : "0";
}

}  // namespace gta3xlwifi::charging
