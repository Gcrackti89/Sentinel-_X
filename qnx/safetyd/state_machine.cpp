#include "state_machine.h"

namespace sentinelx {

SafetyStateMachine::SafetyStateMachine()
    : state_(SafetyState::Stop),
      stop_latched_(true),
      fault_latched_(false),
      emergency_stop_latched_(false) {}

SafetyState SafetyStateMachine::state() const { return state_; }

bool SafetyStateMachine::CanMove() const {
  return state_ == SafetyState::Normal || state_ == SafetyState::Caution;
}

bool SafetyStateMachine::IsEmergencyStopLatched() const {
  return emergency_stop_latched_;
}

void SafetyStateMachine::MarkCaution() {
  if (!stop_latched_ && !fault_latched_) {
    state_ = SafetyState::Caution;
  }
}

void SafetyStateMachine::MarkHealthy(bool caution) {
  if (!stop_latched_ && !fault_latched_) {
    state_ = caution ? SafetyState::Caution : SafetyState::Normal;
  }
}

void SafetyStateMachine::LatchStop() {
  stop_latched_ = true;
  if (!fault_latched_ || emergency_stop_latched_) state_ = SafetyState::Stop;
}

void SafetyStateMachine::MarkFault() {
  fault_latched_ = true;
  if (!emergency_stop_latched_) state_ = SafetyState::Fault;
}

void SafetyStateMachine::LatchEmergencyStop() {
  stop_latched_ = true;
  emergency_stop_latched_ = true;
  state_ = SafetyState::Stop;
}

bool SafetyStateMachine::Recover(bool locally_authorized, bool health_ok) {
  if (emergency_stop_latched_ ||
      (state_ != SafetyState::Stop && state_ != SafetyState::Fault) ||
      !locally_authorized || !health_ok) {
    return false;
  }
  stop_latched_ = false;
  fault_latched_ = false;
  emergency_stop_latched_ = false;
  state_ = SafetyState::Normal;
  return true;
}

bool SafetyStateMachine::ResetEmergencyStop(bool locally_authorized,
                                            bool health_ok) {
  if (!emergency_stop_latched_ || !locally_authorized || !health_ok) {
    return false;
  }
  stop_latched_ = false;
  fault_latched_ = false;
  emergency_stop_latched_ = false;
  state_ = SafetyState::Normal;
  return true;
}

}  // namespace sentinelx
