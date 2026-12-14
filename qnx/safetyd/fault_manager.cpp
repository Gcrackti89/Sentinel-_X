#include "fault_manager.h"

namespace sentinelx {

FaultManager::FaultManager(SafetyStateMachine& state)
    : state_(state), last_fault_{FaultCode::None, 0} {}

void FaultManager::WatchdogExpired(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::WatchdogExpired, monotonic_now_ms};
  state_.LatchStop();
}

void FaultManager::SensorUnavailable(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::SensorUnavailable, monotonic_now_ms};
  state_.LatchStop();
}

void FaultManager::UnsafeClearance(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::UnsafeClearance, monotonic_now_ms};
  state_.LatchStop();
}

void FaultManager::AgentTimeout(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::AgentTimeout, monotonic_now_ms};
  state_.LatchStop();
}

void FaultManager::HealthyHeartbeat(bool caution) {
  state_.MarkHealthy(caution);
}

void FaultManager::ClockUnavailable(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::ClockUnavailable, monotonic_now_ms};
  state_.MarkFault();
}

void FaultManager::InternalError(std::uint64_t monotonic_now_ms) {
  last_fault_ = {FaultCode::InternalError, monotonic_now_ms};
  state_.MarkFault();
}

void FaultManager::Clear() { last_fault_ = {FaultCode::None, 0}; }

FaultRecord FaultManager::last_fault() const { return last_fault_; }

}  // namespace sentinelx
