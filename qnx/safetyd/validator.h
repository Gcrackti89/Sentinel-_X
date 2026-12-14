#ifndef SENTINELX_VALIDATOR_H
#define SENTINELX_VALIDATOR_H

#include <cstdint>

#include "../common/config.h"
#include "../common/messages.h"

namespace sentinelx {

class CommandValidator {
 public:
  CommandValidator();
  RejectReason Validate(const IpcRequest& request, std::int64_t realtime_ms,
                        std::uint64_t monotonic_ms) const;
  RejectReason ValidateEmergencyStop(const IpcRequest& request) const;
  RejectReason ValidateHealthHeartbeat(const IpcRequest& request) const;
  RejectReason ValidateRecovery(const IpcRequest& request,
                                std::int64_t realtime_ms) const;
  RejectReason ValidateEmergencyStopReset(const IpcRequest& request,
                                          std::int64_t realtime_ms) const;
  void CommitEmergencyStop(const IpcRequest& request);
  void CommitAccepted(const IpcRequest& request,
                      std::uint64_t monotonic_ms);
  void SetMotionBaseline(std::uint64_t monotonic_ms);

 private:
  bool IsValidRequestId(const char* request_id) const;
  bool WasRecentlyAccepted(const char* request_id) const;
  RejectReason ValidateIdentity(const IpcRequest& request) const;
  RejectReason ValidateLocalReset(const IpcRequest& request,
                                  std::int64_t realtime_ms,
                                  MessageType expected_type) const;

  std::uint64_t last_sequence_;
  std::size_t replay_cursor_;
  char accepted_ids_[kReplayWindow][kRequestIdSize];
  std::uint64_t last_motion_monotonic_ms_;
  double last_linear_mps_;
  double last_angular_rps_;
  bool has_motion_baseline_;
};

}  // namespace sentinelx

#endif
