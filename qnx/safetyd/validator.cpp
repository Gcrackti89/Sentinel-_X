#include "validator.h"

#include <cmath>
#include <cstring>

#include "../common/config.h"

namespace sentinelx {

CommandValidator::CommandValidator()
    : last_sequence_(0),
      replay_cursor_(0),
      accepted_ids_{},
      last_motion_monotonic_ms_(0),
      last_linear_mps_(0.0),
      last_angular_rps_(0.0),
      has_motion_baseline_(false) {}

RejectReason CommandValidator::Validate(const IpcRequest& request,
                                        std::int64_t realtime_ms,
                                        std::uint64_t monotonic_ms) const {
  if (request.type != MessageType::Proposal ||
      !std::isfinite(request.linear_mps) ||
      !std::isfinite(request.angular_rps) ||
      request.sensor_monotonic_ms != 0 ||
      request.minimum_obstacle_clearance_m != 0.0) {
    return RejectReason::Malformed;
  }
  const RejectReason identity_result = ValidateIdentity(request);
  if (identity_result != RejectReason::None) return identity_result;
  if (realtime_ms <= 0 || monotonic_ms == 0 ||
      request.created_at_ms <= 0 ||
      request.expires_at_ms <= request.created_at_ms) {
    return RejectReason::Malformed;
  }
  if (request.created_at_ms > realtime_ms &&
      request.created_at_ms - realtime_ms > kMaxClockSkewMs) {
    return RejectReason::FutureDated;
  }
  if (realtime_ms >= request.created_at_ms &&
      realtime_ms - request.created_at_ms > kMaxCommandAgeMs) {
    return RejectReason::Stale;
  }
  if (realtime_ms >= request.expires_at_ms) return RejectReason::Expired;
  if (std::abs(request.linear_mps) > kMaxLinearMps) {
    return RejectReason::LinearLimit;
  }
  if (std::abs(request.angular_rps) > kMaxAngularRps) {
    return RejectReason::AngularLimit;
  }
  if (has_motion_baseline_) {
    if (monotonic_ms <= last_motion_monotonic_ms_) {
      return RejectReason::InvalidClock;
    }
    const double elapsed_s =
        static_cast<double>(monotonic_ms - last_motion_monotonic_ms_) / 1000.0;
    const double linear_acceleration =
        std::abs(request.linear_mps - last_linear_mps_) / elapsed_s;
    const double angular_acceleration =
        std::abs(request.angular_rps - last_angular_rps_) / elapsed_s;
    if (linear_acceleration > kMaxLinearAccelerationMps2 ||
        angular_acceleration > kMaxAngularAccelerationRps2) {
      return RejectReason::AccelerationLimit;
    }
  }
  return RejectReason::None;
}

RejectReason CommandValidator::ValidateEmergencyStop(
    const IpcRequest& request) const {
  if (request.type != MessageType::EmergencyStop ||
      !IsValidRequestId(request.request_id) || request.sequence == 0 ||
      request.created_at_ms <= 0 || request.expires_at_ms != 0 ||
      request.sensor_monotonic_ms != 0 ||
      !std::isfinite(request.linear_mps) ||
      !std::isfinite(request.angular_rps) ||
      !std::isfinite(request.minimum_obstacle_clearance_m) ||
      request.linear_mps != 0.0 || request.angular_rps != 0.0 ||
      request.minimum_obstacle_clearance_m != 0.0) {
    return RejectReason::Malformed;
  }
  return RejectReason::None;
}

RejectReason CommandValidator::ValidateHealthHeartbeat(
    const IpcRequest& request) const {
  if (request.type != MessageType::HealthHeartbeat ||
      !IsValidRequestId(request.request_id) || request.sequence == 0 ||
      request.created_at_ms != 0 || request.expires_at_ms != 0 ||
      request.sensor_monotonic_ms == 0 ||
      !std::isfinite(request.linear_mps) ||
      !std::isfinite(request.angular_rps) ||
      !std::isfinite(request.minimum_obstacle_clearance_m) ||
      request.linear_mps != 0.0 || request.angular_rps != 0.0 ||
      request.minimum_obstacle_clearance_m < 0 ||
      request.minimum_obstacle_clearance_m > kMaxSensorRangeM) {
    return RejectReason::Malformed;
  }
  return RejectReason::None;
}

RejectReason CommandValidator::ValidateRecovery(
    const IpcRequest& request, std::int64_t realtime_ms) const {
  return ValidateLocalReset(request, realtime_ms, MessageType::Recovery);
}

RejectReason CommandValidator::ValidateEmergencyStopReset(
    const IpcRequest& request, std::int64_t realtime_ms) const {
  return ValidateLocalReset(request, realtime_ms,
                            MessageType::EmergencyStopReset);
}

RejectReason CommandValidator::ValidateLocalReset(
    const IpcRequest& request, std::int64_t realtime_ms,
    MessageType expected_type) const {
  if (request.type != expected_type ||
      !std::isfinite(request.linear_mps) ||
      !std::isfinite(request.angular_rps) ||
      !std::isfinite(request.minimum_obstacle_clearance_m) ||
      request.sensor_monotonic_ms != 0 || request.linear_mps != 0.0 ||
      request.angular_rps != 0.0 ||
      request.minimum_obstacle_clearance_m != 0.0) {
    return RejectReason::Malformed;
  }
  const RejectReason identity_result = ValidateIdentity(request);
  if (identity_result != RejectReason::None) return identity_result;
  if (realtime_ms <= 0 || request.created_at_ms <= 0 ||
      request.expires_at_ms <= request.created_at_ms) {
    return RejectReason::Malformed;
  }
  if (request.created_at_ms > realtime_ms &&
      request.created_at_ms - realtime_ms > kMaxClockSkewMs) {
    return RejectReason::FutureDated;
  }
  if (realtime_ms >= request.created_at_ms &&
      realtime_ms - request.created_at_ms > kMaxCommandAgeMs) {
    return RejectReason::Stale;
  }
  if (realtime_ms >= request.expires_at_ms) return RejectReason::Expired;
  return RejectReason::None;
}

void CommandValidator::CommitEmergencyStop(const IpcRequest& request) {
  if (request.sequence > last_sequence_) last_sequence_ = request.sequence;
  std::memcpy(accepted_ids_[replay_cursor_], request.request_id,
              kRequestIdSize);
  replay_cursor_ = (replay_cursor_ + 1) % kReplayWindow;
}

void CommandValidator::CommitAccepted(const IpcRequest& request,
                                      std::uint64_t monotonic_ms) {
  last_sequence_ = request.sequence;
  std::memcpy(accepted_ids_[replay_cursor_], request.request_id,
              kRequestIdSize);
  replay_cursor_ = (replay_cursor_ + 1) % kReplayWindow;
  if (request.type == MessageType::Proposal) {
    last_linear_mps_ = request.linear_mps;
    last_angular_rps_ = request.angular_rps;
    last_motion_monotonic_ms_ = monotonic_ms;
    has_motion_baseline_ = true;
  } else if (request.type == MessageType::Recovery ||
             request.type == MessageType::EmergencyStopReset) {
    SetMotionBaseline(monotonic_ms);
  }
}

void CommandValidator::SetMotionBaseline(std::uint64_t monotonic_ms) {
  last_motion_monotonic_ms_ = monotonic_ms;
  last_linear_mps_ = 0.0;
  last_angular_rps_ = 0.0;
  has_motion_baseline_ = monotonic_ms != 0;
}

RejectReason CommandValidator::ValidateIdentity(
    const IpcRequest& request) const {
  if (!IsValidRequestId(request.request_id) || request.sequence == 0) {
    return RejectReason::Malformed;
  }
  if (WasRecentlyAccepted(request.request_id)) {
    return RejectReason::DuplicateRequestId;
  }
  if (request.sequence <= last_sequence_) return RejectReason::StaleSequence;
  return RejectReason::None;
}

bool CommandValidator::IsValidRequestId(const char* request_id) const {
  if (request_id == nullptr) return false;
  for (std::size_t i = 0; i < kRequestIdSize - 1; ++i) {
    const char value = request_id[i];
    if (!((value >= '0' && value <= '9') ||
          (value >= 'a' && value <= 'f'))) {
      return false;
    }
  }
  return request_id[kRequestIdSize - 1] == '\0';
}

bool CommandValidator::WasRecentlyAccepted(const char* request_id) const {
  for (std::size_t i = 0; i < kReplayWindow; ++i) {
    if (accepted_ids_[i][0] != '\0' &&
        std::strncmp(accepted_ids_[i], request_id, kRequestIdSize) == 0) {
      return true;
    }
  }
  return false;
}

}  // namespace sentinelx
