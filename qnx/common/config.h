#ifndef SENTINELX_CONFIG_H
#define SENTINELX_CONFIG_H

#include <cstddef>
#include <cstdint>

namespace sentinelx {

constexpr double kMaxLinearMps = 1.0;
constexpr double kMaxAngularRps = 1.5;
constexpr double kMaxLinearAccelerationMps2 = 0.8;
constexpr double kMaxAngularAccelerationRps2 = 2.0;
constexpr double kCautionMaxLinearMps = 0.25;
constexpr double kCautionMaxAngularRps = 0.5;
constexpr std::int64_t kMaxCommandAgeMs = 500;
constexpr std::int64_t kMaxClockSkewMs = 1000;
constexpr std::int64_t kMaxSensorAgeMs = 250;
constexpr double kMinimumClearanceM = 0.25;
constexpr double kCautionClearanceM = 1.0;
constexpr double kMaxSensorRangeM = 50.0;
constexpr double kAssumedDecelerationMps2 = 0.8;
constexpr double kMaxActuationDelayS = 0.2;
constexpr std::uint64_t kWatchdogTimeoutMs = 2000;
constexpr std::uint64_t kAgentTimeoutMs = 2000;
constexpr std::size_t kMaxFrameBytes = 1024;
constexpr std::size_t kReplayWindow = 256;
constexpr int kNormalTcpPort = 8765;
constexpr int kEmergencyStopTcpPort = 8766;
constexpr int kNormalGatewayPriority = 10;
constexpr int kEmergencyStopGatewayPriority = 20;
constexpr std::uint64_t kIpcTimeoutMs = 250;
constexpr char kSupervisorServiceName[] = "sentinelx.safetyd";

}  // namespace sentinelx

#endif
