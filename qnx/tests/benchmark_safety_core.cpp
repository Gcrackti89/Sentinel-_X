#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <thread>
#include <vector>

#include "../common/config.h"
#include "../common/messages.h"
#include "../common/protocol.h"
#include "../safetyd/supervisor.h"

namespace {

using Clock = std::chrono::steady_clock;
constexpr std::int64_t kRealtimeBaseMs = 1700000000000LL;
constexpr std::uint64_t kMonotonicBaseMs = 1000000;
constexpr std::size_t kDefaultIterations = 10000;

void SetRequestId(char* destination, std::uint64_t value) {
  std::snprintf(destination, sentinelx::kRequestIdSize, "%032llx",
                static_cast<unsigned long long>(value));
}

sentinelx::IpcRequest MakeHeartbeat(std::uint64_t sequence,
                                   std::uint64_t monotonic_ms) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::HealthHeartbeat;
  SetRequestId(request.request_id, sequence);
  request.sequence = sequence;
  request.sensor_monotonic_ms = monotonic_ms;
  request.minimum_obstacle_clearance_m = 10.0;
  return request;
}

sentinelx::IpcRequest MakeRecovery(std::int64_t realtime_ms) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Recovery;
  SetRequestId(request.request_id, 0xabcdef);
  request.sequence = 1;
  request.created_at_ms = realtime_ms;
  request.expires_at_ms = realtime_ms + sentinelx::kMaxCommandAgeMs;
  return request;
}

bool StartSupervisor(sentinelx::SafetySupervisor& supervisor) {
  const auto heartbeat =
      MakeHeartbeat(1, kMonotonicBaseMs);
  const auto heartbeat_result = supervisor.Process(
      heartbeat, kRealtimeBaseMs, kMonotonicBaseMs);
  if (heartbeat_result.approved != 1) return false;

  const auto recovery = MakeRecovery(kRealtimeBaseMs);
  const auto recovery_result = supervisor.Process(
      recovery, kRealtimeBaseMs + 1, kMonotonicBaseMs + 1, true);
  return recovery_result.approved == 1 &&
         supervisor.state() == sentinelx::SafetyState::Normal;
}

sentinelx::IpcRequest MakeProposal(std::uint64_t sequence,
                                   std::int64_t realtime_ms,
                                   double linear_mps) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Proposal;
  SetRequestId(request.request_id, sequence);
  request.sequence = sequence;
  request.created_at_ms = realtime_ms;
  request.expires_at_ms = realtime_ms + sentinelx::kMaxCommandAgeMs;
  request.linear_mps = linear_mps;
  return request;
}

double Percentile(std::vector<std::uint64_t> values, double percentile) {
  std::sort(values.begin(), values.end());
  const auto rank = static_cast<std::size_t>(
      std::ceil(percentile * static_cast<double>(values.size())));
  return static_cast<double>(values[std::max<std::size_t>(rank, 1) - 1]);
}

bool BuildProposalFrame(const sentinelx::IpcRequest& request, char* frame,
                        std::size_t capacity, std::size_t* length) {
  if (frame == nullptr || length == nullptr) return false;
  const int count = std::snprintf(
      frame, capacity,
      "{\"version\":1,\"type\":\"proposal\",\"request_id\":\"%s\","
      "\"sequence\":%llu,\"created_at_ms\":%lld,\"expires_at_ms\":%lld,"
      "\"linear_mps\":%.2f,\"angular_rps\":0.0}",
      request.request_id,
      static_cast<unsigned long long>(request.sequence),
      static_cast<long long>(request.created_at_ms),
      static_cast<long long>(request.expires_at_ms), request.linear_mps);
  if (count < 0 || static_cast<std::size_t>(count) >= capacity) return false;
  *length = static_cast<std::size_t>(count);
  return *length <= sentinelx::kMaxFrameBytes;
}

bool Measure(std::size_t iterations) {
  sentinelx::SafetySupervisor validation_supervisor;
  sentinelx::SafetySupervisor message_supervisor;
  if (!StartSupervisor(validation_supervisor) ||
      !StartSupervisor(message_supervisor)) {
    std::fprintf(stderr, "benchmark setup failed to arm the host supervisor\n");
    return false;
  }

  std::vector<std::uint64_t> validation_ns;
  std::vector<std::uint64_t> message_ns;
  validation_ns.reserve(iterations);
  message_ns.reserve(iterations);
  std::size_t rejected_commands = 0;

  for (std::size_t index = 0; index < iterations; ++index) {
    const auto step = static_cast<std::uint64_t>(index + 1);
    const std::uint64_t monotonic_ms =
        kMonotonicBaseMs + 1 + step * 125;
    const std::int64_t realtime_ms =
        kRealtimeBaseMs + 1 + static_cast<std::int64_t>(step * 125);
    const auto heartbeat =
        MakeHeartbeat(step + 1, monotonic_ms);
    const auto validation_heartbeat = validation_supervisor.Process(
        heartbeat, realtime_ms, monotonic_ms);
    const auto message_heartbeat =
        message_supervisor.Process(heartbeat, realtime_ms, monotonic_ms);
    if (validation_heartbeat.approved != 1 ||
        message_heartbeat.approved != 1) {
      std::fprintf(stderr, "benchmark sensor heartbeat was rejected\n");
      return false;
    }

    const std::uint64_t valid_sequence = step * 2;
    const auto proposal = MakeProposal(valid_sequence, realtime_ms, 0.1);
    const auto validation_start = Clock::now();
    const auto validation_result = validation_supervisor.Process(
        proposal, realtime_ms, monotonic_ms);
    const auto validation_end = Clock::now();
    validation_ns.push_back(static_cast<std::uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(
            validation_end - validation_start)
            .count()));
    if (validation_result.approved != 1) {
      std::fprintf(stderr, "valid proposal was rejected: reason=%u\n",
                   static_cast<unsigned>(validation_result.reason));
      return false;
    }

    const auto invalid_proposal =
        MakeProposal(valid_sequence + 1, realtime_ms, 1.1);
    const auto invalid_result = validation_supervisor.Process(
        invalid_proposal, realtime_ms, monotonic_ms);
    if (invalid_result.approved != 0 ||
        invalid_result.reason != sentinelx::RejectReason::LinearLimit) {
      std::fprintf(stderr, "unsafe proposal was not rejected by the limit\n");
      return false;
    }
    ++rejected_commands;

    char frame[sentinelx::kMaxFrameBytes]{};
    std::size_t frame_length = 0;
    if (!BuildProposalFrame(proposal, frame, sizeof(frame), &frame_length)) {
      std::fprintf(stderr, "benchmark proposal frame could not be built\n");
      return false;
    }

    const auto message_start = Clock::now();
    sentinelx::IpcRequest parsed{};
    const bool parsed_ok =
        sentinelx::ParseProtocolFrame(frame, frame_length, &parsed);
    const auto message_result =
        parsed_ok ? message_supervisor.Process(parsed, realtime_ms, monotonic_ms)
                  : sentinelx::IpcResponse{};
    char response_frame[sentinelx::kMaxFrameBytes]{};
    std::size_t response_length = 0;
    const bool formatted =
        parsed_ok && message_result.approved == 1 &&
        sentinelx::FormatDecisionFrame(message_result, response_frame,
                                       sizeof(response_frame),
                                       &response_length);
    const auto message_end = Clock::now();
    message_ns.push_back(static_cast<std::uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(message_end -
                                                             message_start)
            .count()));
    if (!formatted || response_length == 0) {
      std::fprintf(stderr, "valid framed proposal did not complete\n");
      return false;
    }
  }

  sentinelx::SafetySupervisor watchdog_supervisor;
  if (!StartSupervisor(watchdog_supervisor)) {
    std::fprintf(stderr, "watchdog benchmark setup failed\n");
    return false;
  }
  const auto fault_start = Clock::now();
  bool fault_detected = false;
  while (Clock::now() - fault_start < std::chrono::seconds(5)) {
    const auto elapsed_ms =
        std::chrono::duration_cast<std::chrono::milliseconds>(
            Clock::now() - fault_start)
            .count();
    watchdog_supervisor.WatchdogTick(
        kMonotonicBaseMs + 1 + static_cast<std::uint64_t>(elapsed_ms));
    if (watchdog_supervisor.state() == sentinelx::SafetyState::Stop) {
      fault_detected = true;
      break;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  const double fault_detection_ms =
      std::chrono::duration<double, std::milli>(Clock::now() - fault_start)
          .count();
  if (!fault_detected || fault_detection_ms < 1900.0) {
    std::fprintf(stderr, "watchdog fault detection timing was invalid\n");
    return false;
  }

  std::printf("scope=portable_host_cpp_core_not_qnx\n");
  std::printf("iterations=%zu\n", iterations);
  std::printf("command_validation_p50_ns=%.0f\n",
              Percentile(validation_ns, 0.50));
  std::printf("command_validation_p95_ns=%.0f\n",
              Percentile(validation_ns, 0.95));
  std::printf("command_validation_p99_ns=%.0f\n",
              Percentile(validation_ns, 0.99));
  std::printf("message_processing_p50_ns=%.0f\n",
              Percentile(message_ns, 0.50));
  std::printf("message_processing_p95_ns=%.0f\n",
              Percentile(message_ns, 0.95));
  std::printf("message_processing_p99_ns=%.0f\n",
              Percentile(message_ns, 0.99));
  std::printf("unsafe_command_rejections=%zu\n", rejected_commands);
  std::printf("watchdog_configured_timeout_ms=%llu\n",
              static_cast<unsigned long long>(sentinelx::kWatchdogTimeoutMs));
  std::printf("watchdog_observed_detection_ms=%.3f\n", fault_detection_ms);
  return rejected_commands == iterations;
}

}  // namespace

int main(int argc, char** argv) {
  std::size_t iterations = kDefaultIterations;
  if (argc > 1) {
    char* end = nullptr;
    const auto parsed = std::strtoull(argv[1], &end, 10);
    if (end == argv[1] || *end != '\0' || parsed == 0 ||
        parsed > 1000000) {
      std::fprintf(stderr, "iterations must be in [1, 1000000]\n");
      return 2;
    }
    iterations = static_cast<std::size_t>(parsed);
  }
  return Measure(iterations) ? 0 : 1;
}
