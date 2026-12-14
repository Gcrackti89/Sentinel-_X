#include "ipc_server.h"

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <ctime>

#include <sys/dispatch.h>
#include <sys/neutrino.h>

#include "../common/config.h"
#include "../common/messages.h"
#include "supervisor.h"

namespace sentinelx {
namespace {

std::int64_t RealtimeMs() {
  struct timespec value;
  if (clock_gettime(CLOCK_REALTIME, &value) != 0) return 0;
  return static_cast<std::int64_t>(value.tv_sec) * 1000 +
         value.tv_nsec / 1000000;
}

std::uint64_t MonotonicMs() {
  struct timespec value;
  if (clock_gettime(CLOCK_MONOTONIC, &value) != 0) return 0;
  return static_cast<std::uint64_t>(value.tv_sec) * 1000 +
         value.tv_nsec / 1000000;
}

}  // namespace

int RunIpcServer(int trusted_health_pid, int trusted_recovery_pid) {
  if (trusted_health_pid <= 0 || trusted_recovery_pid <= 0 ||
      trusted_health_pid == trusted_recovery_pid) {
    return EINVAL;
  }
  name_attach_t* attachment = name_attach(nullptr, kSupervisorServiceName, 0);
  if (attachment == nullptr) return errno;
  const int channel = attachment->chid;

  SafetySupervisor supervisor;
  alignas(8) char receive_buffer[sizeof(IpcRequest) + 1]{};

  for (;;) {
    struct timespec receive_timeout;
    receive_timeout.tv_sec = 0;
    receive_timeout.tv_nsec = 100000000;
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, nullptr,
                     &receive_timeout, nullptr) == -1) {
      supervisor.RecordInternalError(MonotonicMs());
      continue;
    }
    const int rcvid =
        MsgReceive(channel, receive_buffer, sizeof(receive_buffer), nullptr);
    if (rcvid == -1) {
      if (errno == EINTR) continue;
      if (errno == ETIMEDOUT) {
        supervisor.WatchdogTick(MonotonicMs());
        continue;
      }
      supervisor.RecordInternalError(MonotonicMs());
      continue;
    }
    if (rcvid == 0) continue;

    struct _msg_info info;
    if (MsgInfo(rcvid, &info) == -1) {
      const int error = errno;
      supervisor.RecordInternalError(MonotonicMs());
      MsgError(rcvid, error);
      continue;
    }
    IpcRequest request{};
    IpcResponse response{};
    if (info.msglen != static_cast<int>(sizeof(IpcRequest))) {
      response.state = supervisor.state();
      response.reason = RejectReason::Malformed;
      MsgReply(rcvid, EOK, &response, sizeof(response));
      continue;
    }
    std::memcpy(&request, receive_buffer, sizeof(request));
    if (request.type == MessageType::HealthHeartbeat &&
        info.pid != trusted_health_pid) {
      response.state = supervisor.state();
      response.reason = RejectReason::UnauthorizedHealthSource;
      response.sequence = request.sequence;
      std::memcpy(response.request_id, request.request_id, kRequestIdSize);
      response.request_id[kRequestIdSize - 1] = '\0';
    } else if ((request.type == MessageType::Recovery ||
                request.type == MessageType::EmergencyStopReset) &&
               info.pid != trusted_recovery_pid) {
      response.state = supervisor.state();
      response.reason = RejectReason::RecoveryDenied;
      response.sequence = request.sequence;
      std::memcpy(response.request_id, request.request_id, kRequestIdSize - 1);
      response.request_id[kRequestIdSize - 1] = '\0';
    } else {
      response = supervisor.Process(
          request, RealtimeMs(), MonotonicMs(),
          (request.type == MessageType::Recovery ||
           request.type == MessageType::EmergencyStopReset) &&
              info.pid == trusted_recovery_pid);
    }
    if (MsgReply(rcvid, EOK, &response, sizeof(response)) == -1) {
      supervisor.RecordInternalError(MonotonicMs());
    }
  }
}

}  // namespace sentinelx
