#include "supervisor.h"

#include <cmath>
#include <cstring>

#include "../common/config.h"

namespace sentinelx {

SafetySupervisor::SafetySupervisor()
    : state_(),
      validator_(),
      sensor_watchdog_(kWatchdogTimeoutMs),
      agent_watchdog_(kAgentTimeoutMs),
      faults_(state_),
      sensor_valid_(false),
      sensor_monotonic_ms_(0),
      minimum_obstacle_clearance_m_(0.0),
      motion_baseline_set_(false),
      last_health_sequence_(0) {}

IpcResponse SafetySupervisor::Process(const IpcRequest& request,
                                      std::int64_t realtime_ms,
                                      std::uint64_t monotonic_ms,
                                      bool recovery_authorized) {
  WatchdogTick(monotonic_ms);

  if (request.type == MessageType::EmergencyStop) {
    const RejectReason result = validator_.ValidateEmergencyStop(request);
    if (result == RejectReason::None) {
      state_.LatchEmergencyStop();
      validator_.CommitEmergencyStop(request);
      return MakeResponse(request, true, RejectReason::None);
    }
    return MakeResponse(request, false, result);
  }

  if (request.type == MessageType::HealthHeartbeat) {
    const RejectReason validation =
        validator_.ValidateHealthHeartbeat(request);
    if (validation != RejectReason::None) {
      sensor_valid_ = false;
      faults_.SensorUnavailable(monotonic_ms);
      return MakeResponse(request, false, validation);
    }
    if (monotonic_ms == 0) {
      faults_.ClockUnavailable(monotonic_ms);
      sensor_valid_ = false;
      return MakeResponse(request, false, RejectReason::InvalidClock);
    }
    if (request.sequence <= last_health_sequence_ ||
        request.sensor_monotonic_ms <= sensor_monotonic_ms_ ||
        request.sensor_monotonic_ms > monotonic_ms ||
        monotonic_ms - request.sensor_monotonic_ms > kMaxSensorAgeMs) {
      sensor_valid_ = false;
      faults_.SensorUnavailable(monotonic_ms);
      return MakeResponse(request, false, RejectReason::SensorStale);
    }

    sensor_monotonic_ms_ = request.sensor_monotonic_ms;
    last_health_sequence_ = request.sequence;
    minimum_obstacle_clearance_m_ = request.minimum_obstacle_clearance_m;
    sensor_valid_ = true;
    sensor_watchdog_.Feed(monotonic_ms);
    if (!motion_baseline_set_) {
      validator_.SetMotionBaseline(monotonic_ms);
      motion_baseline_set_ = true;
    }

    if (minimum_obstacle_clearance_m_ < kMinimumClearanceM) {
      faults_.UnsafeClearance(monotonic_ms);
      return MakeResponse(request, false, RejectReason::UnsafeClearance);
    }
    faults_.HealthyHeartbeat(
        minimum_obstacle_clearance_m_ <= kCautionClearanceM);
    return MakeResponse(request, true, RejectReason::None);
  }

  if (request.type == MessageType::EmergencyStopReset) {
    if (!recovery_authorized) {
      return MakeResponse(request, false, RejectReason::RecoveryDenied);
    }
    const RejectReason validation =
        validator_.ValidateEmergencyStopReset(request, realtime_ms);
    if (validation != RejectReason::None) {
      return MakeResponse(request, false, validation);
    }
    const bool health_ok =
        monotonic_ms != 0 && SensorIsFresh(monotonic_ms) &&
        !sensor_watchdog_.Expired(monotonic_ms) &&
        minimum_obstacle_clearance_m_ >= kMinimumClearanceM;
    if (!state_.ResetEmergencyStop(true, health_ok)) {
      return MakeResponse(request, false, RejectReason::RecoveryDenied);
    }
    validator_.CommitAccepted(request, monotonic_ms);
    agent_watchdog_.Feed(monotonic_ms);
    motion_baseline_set_ = true;
    faults_.Clear();
    faults_.HealthyHeartbeat(
        minimum_obstacle_clearance_m_ <= kCautionClearanceM);
    return MakeResponse(request, true, RejectReason::None);
  }

  if (request.type == MessageType::Recovery) {
    if (!recovery_authorized) {
      return MakeResponse(request, false, RejectReason::RecoveryDenied);
    }
    const RejectReason validation =
        validator_.ValidateRecovery(request, realtime_ms);
    if (validation != RejectReason::None) {
      return MakeResponse(request, false, validation);
    }
    if (state_.IsEmergencyStopLatched()) {
      return MakeResponse(request, false, RejectReason::EmergencyStopLatched);
    }
    const bool health_ok =
        monotonic_ms != 0 && SensorIsFresh(monotonic_ms) &&
        !sensor_watchdog_.Expired(monotonic_ms) &&
        minimum_obstacle_clearance_m_ >= kMinimumClearanceM;
    if (!state_.Recover(true, health_ok)) {
      return MakeResponse(request, false, RejectReason::RecoveryDenied);
    }
    validator_.CommitAccepted(request, monotonic_ms);
    agent_watchdog_.Feed(monotonic_ms);
    motion_baseline_set_ = true;
    faults_.Clear();
    faults_.HealthyHeartbeat(
        minimum_obstacle_clearance_m_ <= kCautionClearanceM);
    return MakeResponse(request, true, RejectReason::None);
  }

  if (request.type != MessageType::Proposal) {
    return MakeResponse(request, false, RejectReason::Malformed);
  }
  if (realtime_ms <= 0 || monotonic_ms == 0) {
    faults_.ClockUnavailable(monotonic_ms);
    return MakeResponse(request, false, RejectReason::InvalidClock);
  }
  if (!state_.CanMove()) {
    return MakeResponse(request, false, StateRejectReason());
  }
  if (!SensorIsFresh(monotonic_ms)) {
    sensor_valid_ = false;
    faults_.SensorUnavailable(monotonic_ms);
    return MakeResponse(request, false, RejectReason::SensorStale);
  }

  const RejectReason validation =
      validator_.Validate(request, realtime_ms, monotonic_ms);
  if (validation != RejectReason::None) {
    return MakeResponse(request, false, validation);
  }

  const double speed = std::abs(request.linear_mps);
  const double required_clearance =
      kMinimumClearanceM + speed * kMaxActuationDelayS +
      speed * speed / (2.0 * kAssumedDecelerationMps2);
  if (minimum_obstacle_clearance_m_ < required_clearance) {
    faults_.UnsafeClearance(monotonic_ms);
    return MakeResponse(request, false, RejectReason::UnsafeClearance);
  }

  const bool caution =
      minimum_obstacle_clearance_m_ <= kCautionClearanceM;
  if (caution &&
      (std::abs(request.linear_mps) > kCautionMaxLinearMps ||
       std::abs(request.angular_rps) > kCautionMaxAngularRps)) {
    faults_.HealthyHeartbeat(true);
    return MakeResponse(request, false, RejectReason::CautionSpeedLimit);
  }

  faults_.HealthyHeartbeat(caution);
  validator_.CommitAccepted(request, monotonic_ms);
  agent_watchdog_.Feed(monotonic_ms);
  return MakeResponse(request, true, RejectReason::None);
}

void SafetySupervisor::WatchdogTick(std::uint64_t monotonic_ms) {
  if (monotonic_ms == 0) {
    faults_.ClockUnavailable(monotonic_ms);
    sensor_valid_ = false;
    return;
  }
  if (agent_watchdog_.Expired(monotonic_ms)) {
    faults_.AgentTimeout(monotonic_ms);
  }
  if (sensor_watchdog_.Expired(monotonic_ms)) {
    sensor_valid_ = false;
    faults_.WatchdogExpired(monotonic_ms);
  }
}

void SafetySupervisor::RecordInternalError(std::uint64_t monotonic_ms) {
  faults_.InternalError(monotonic_ms);
}

SafetyState SafetySupervisor::state() const { return state_.state(); }

bool SafetySupervisor::CanMove() const { return state_.CanMove(); }

IpcResponse SafetySupervisor::MakeResponse(const IpcRequest& request,
                                           bool approved,
                                           RejectReason reason) const {
  IpcResponse response{};
  response.approved = approved ? 1U : 0U;
  response.state = state_.state();
  response.reason = reason;
  response.sequence = request.sequence;
  std::memcpy(response.request_id, request.request_id, kRequestIdSize - 1);
  response.request_id[kRequestIdSize - 1] = '\0';
  return response;
}

bool SafetySupervisor::SensorIsFresh(std::uint64_t monotonic_ms) const {
  return sensor_valid_ && sensor_monotonic_ms_ <= monotonic_ms &&
         monotonic_ms - sensor_monotonic_ms_ <= kMaxSensorAgeMs;
}

RejectReason SafetySupervisor::StateRejectReason() const {
  if (state_.state() == SafetyState::Fault) return RejectReason::FaultLatched;
  if (state_.IsEmergencyStopLatched()) {
    return RejectReason::EmergencyStopLatched;
  }
  switch (faults_.last_fault().code) {
    case FaultCode::WatchdogExpired:
      return RejectReason::Watchdog;
    case FaultCode::SensorUnavailable:
      return RejectReason::SensorStale;
    case FaultCode::UnsafeClearance:
      return RejectReason::UnsafeClearance;
    case FaultCode::AgentTimeout:
      return RejectReason::AgentTimeout;
    case FaultCode::ClockUnavailable:
      return RejectReason::InvalidClock;
    case FaultCode::InternalError:
      return RejectReason::FaultLatched;
    case FaultCode::None:
      return RejectReason::StopLatched;
  }
  return RejectReason::FaultLatched;
}

}  // namespace sentinelx
