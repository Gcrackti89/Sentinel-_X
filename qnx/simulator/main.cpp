#include <cstdio>
#include <cstring>

#include "../common/messages.h"
#include "../safetyd/supervisor.h"
#include "robot_model.h"

namespace {

constexpr std::int64_t kRealtimeStartMs = 100000;
constexpr std::uint64_t kStartMonotonicMs = 1000;
constexpr std::uint64_t kStepMs = 250;
constexpr double kStepS = 0.25;
constexpr std::uint64_t kCommandCount = 8;

sentinelx::IpcRequest Heartbeat(const sentinelx::SensorSnapshot& sensor) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::HealthHeartbeat;
  std::memcpy(request.request_id, "abcdef0123456789abcdef0123456789",
              sentinelx::kRequestIdSize);
  request.sequence = sensor.monotonic_ms;
  request.sensor_monotonic_ms = sensor.monotonic_ms;
  request.minimum_obstacle_clearance_m =
      sensor.minimum_obstacle_clearance_m;
  return request;
}

sentinelx::IpcRequest Proposal(std::uint64_t sequence,
                               std::uint64_t monotonic_ms) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Proposal;
  std::snprintf(request.request_id, sizeof(request.request_id),
                "%032llx", static_cast<unsigned long long>(sequence));
  request.sequence = sequence;
  request.created_at_ms =
      kRealtimeStartMs +
      static_cast<std::int64_t>(monotonic_ms - kStartMonotonicMs);
  request.expires_at_ms = request.created_at_ms + 500;
  request.linear_mps = 0.1;
  request.angular_rps = 0.0;
  return request;
}

sentinelx::IpcRequest Recovery(std::uint64_t sequence) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Recovery;
  std::memcpy(request.request_id, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
              sentinelx::kRequestIdSize);
  request.sequence = sequence;
  request.created_at_ms = kRealtimeStartMs;
  request.expires_at_ms = kRealtimeStartMs + 500;
  return request;
}

}  // namespace

int main() {
  sentinelx::SafetySupervisor supervisor;
  sentinelx::RobotModel robot;
  sentinelx::SensorSnapshot sensor = robot.Snapshot();
  auto response =
      supervisor.Process(Heartbeat(sensor), kRealtimeStartMs, sensor.monotonic_ms);
  if (response.approved == 0) {
    std::fprintf(stderr, "simulator: initial sensor heartbeat rejected\n");
    return 1;
  }
  response =
      supervisor.Process(Recovery(1), kRealtimeStartMs + 1,
                         sensor.monotonic_ms + 1, true);
  if (response.approved == 0) {
    std::fprintf(stderr, "simulator: local startup recovery rejected\n");
    return 1;
  }

  for (std::uint64_t sequence = 1; sequence <= kCommandCount; ++sequence) {
    const std::uint64_t command_time =
        sensor.monotonic_ms + kStepMs;
    const std::int64_t realtime =
        kRealtimeStartMs +
        static_cast<std::int64_t>(command_time - kStartMonotonicMs);
    response =
        supervisor.Process(Proposal(sequence + 1, command_time), realtime,
                           command_time);
    if (response.approved == 0) {
      std::fprintf(stderr, "simulator: proposal rejected, reason=%u\n",
                   static_cast<unsigned int>(response.reason));
      return 1;
    }
    if (!robot.Advance(0.1, 0.0, kStepS, command_time)) {
      std::fprintf(stderr, "simulator: invalid virtual robot step\n");
      return 1;
    }
    sensor = robot.Snapshot();
    response = supervisor.Process(
        Heartbeat(sensor),
        kRealtimeStartMs +
            static_cast<std::int64_t>(sensor.monotonic_ms -
                                      kStartMonotonicMs),
        sensor.monotonic_ms);
    if (response.approved == 0) {
      std::fprintf(stderr, "simulator: sensor heartbeat rejected\n");
      return 1;
    }
    std::printf("sequence=%llu state=%u x=%.3f clearance=%.3f\n",
                static_cast<unsigned long long>(sequence),
                static_cast<unsigned int>(response.state), robot.x_m(),
                sensor.minimum_obstacle_clearance_m);
  }
  return 0;
}
