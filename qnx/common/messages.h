#ifndef SENTINELX_MESSAGES_H
#define SENTINELX_MESSAGES_H

#include <cstddef>
#include <cstdint>

namespace sentinelx {

constexpr std::size_t kRequestIdSize = 33;

enum class MessageType : std::uint32_t {
  Proposal = 1,
  EmergencyStop = 2,
  HealthHeartbeat = 3,
  Recovery = 4,
  GatewayPing = 5,
  EmergencyStopReset = 6,
};

enum class SafetyState : std::uint32_t {
  Normal = 0,
  Caution = 1,
  Stop = 2,
  Fault = 3,
};

enum class RejectReason : std::uint32_t {
  None = 0,
  Malformed = 1,
  StaleSequence = 2,
  DuplicateRequestId = 3,
  Stale = 4,
  Expired = 5,
  FutureDated = 6,
  LinearLimit = 7,
  AngularLimit = 8,
  InvalidClock = 9,
  Watchdog = 10,
  FaultLatched = 11,
  EmergencyStopLatched = 12,
  SensorStale = 13,
  UnsafeClearance = 14,
  UnauthorizedHealthSource = 15,
  AccelerationLimit = 16,
  CautionSpeedLimit = 17,
  RecoveryDenied = 18,
  StopLatched = 19,
  AgentTimeout = 20,
};

struct IpcRequest {
  MessageType type;
  char request_id[kRequestIdSize];
  std::uint64_t sequence;
  std::int64_t created_at_ms;
  std::int64_t expires_at_ms;
  std::uint64_t sensor_monotonic_ms;
  double linear_mps;
  double angular_rps;
  double minimum_obstacle_clearance_m;
};

struct IpcResponse {
  std::uint32_t approved;
  SafetyState state;
  RejectReason reason;
  std::uint64_t sequence;
  char request_id[kRequestIdSize];
};

}  // namespace sentinelx

#endif
