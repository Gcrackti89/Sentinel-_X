#ifndef SENTINELX_SUPERVISOR_H
#define SENTINELX_SUPERVISOR_H

#include <cstdint>

#include "../common/messages.h"
#include "fault_manager.h"
#include "state_machine.h"
#include "validator.h"
#include "watchdog.h"

namespace sentinelx {

class SafetySupervisor {
 public:
  SafetySupervisor();
  IpcResponse Process(const IpcRequest& request, std::int64_t realtime_ms,
                      std::uint64_t monotonic_ms,
                      bool recovery_authorized = false);
  void WatchdogTick(std::uint64_t monotonic_ms);
  void RecordInternalError(std::uint64_t monotonic_ms);
  SafetyState state() const;
  bool CanMove() const;

 private:
  IpcResponse MakeResponse(const IpcRequest& request, bool approved,
                           RejectReason reason) const;
  bool SensorIsFresh(std::uint64_t monotonic_ms) const;
  RejectReason StateRejectReason() const;

  SafetyStateMachine state_;
  CommandValidator validator_;
  Watchdog sensor_watchdog_;
  Watchdog agent_watchdog_;
  FaultManager faults_;
  bool sensor_valid_;
  std::uint64_t sensor_monotonic_ms_;
  double minimum_obstacle_clearance_m_;
  bool motion_baseline_set_;
  std::uint64_t last_health_sequence_;
};

}  // namespace sentinelx

#endif
