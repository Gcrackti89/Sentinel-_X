#ifndef SENTINELX_FAULT_MANAGER_H
#define SENTINELX_FAULT_MANAGER_H

#include <cstdint>

#include "state_machine.h"

namespace sentinelx {

enum class FaultCode : std::uint32_t {
  None = 0,
  WatchdogExpired = 1,
  ClockUnavailable = 2,
  InternalError = 3,
  SensorUnavailable = 4,
  UnsafeClearance = 5,
  AgentTimeout = 6,
};

struct FaultRecord {
  FaultCode code;
  std::uint64_t observed_at_ms;
};

class FaultManager {
 public:
  explicit FaultManager(SafetyStateMachine& state);
  void WatchdogExpired(std::uint64_t monotonic_now_ms);
  void SensorUnavailable(std::uint64_t monotonic_now_ms);
  void UnsafeClearance(std::uint64_t monotonic_now_ms);
  void AgentTimeout(std::uint64_t monotonic_now_ms);
  void HealthyHeartbeat(bool caution);
  void ClockUnavailable(std::uint64_t monotonic_now_ms);
  void InternalError(std::uint64_t monotonic_now_ms);
  void Clear();
  FaultRecord last_fault() const;

 private:
  SafetyStateMachine& state_;
  FaultRecord last_fault_;
};

}  // namespace sentinelx

#endif
