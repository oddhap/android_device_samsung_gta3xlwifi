// SPDX-License-Identifier: Apache-2.0
#include "ChargeHold.h"

#include <cassert>
#include <cstdio>
#include <cstring>

using namespace gta3xlwifi::charging;

int main() {
    assert(ParseChargingEnabled("1\n") == true);
    assert(ParseChargingEnabled("0\n") == false);
    assert(ParseChargingEnabled("1") == true);
    assert(ParseChargingEnabled("0") == false);
    assert(!ParseChargingEnabled(""));
    assert(!ParseChargingEnabled("2\n"));
    assert(!ParseChargingEnabled("10\n"));
    assert(!ParseChargingEnabled("-1\n"));
    assert(ChargingEnabledValue(true) == "1");
    assert(ChargingEnabledValue(false) == "0");
    assert(std::strcmp(kChargeHoldNode, "/sys/devices/platform/battery/power_supply/battery/hmt_ta_charge") == 0);
    std::puts("PASS gta3xlwifi-charge-hold-test (11 cases)");
    return 0;
}
