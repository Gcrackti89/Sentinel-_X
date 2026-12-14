#include "ipc_client.h"

#include <cerrno>
#include <ctime>
#include <sys/dispatch.h>
#include <sys/neutrino.h>

#include "../common/config.h"

namespace sentinelx {

bool ForwardToSupervisor(const IpcRequest& request, IpcResponse* response) {
  if (response == nullptr) return false;
  const int coid = name_open(kSupervisorServiceName, 0);
  if (coid == -1) return false;
  struct timespec timeout;
  timeout.tv_sec = static_cast<time_t>(kIpcTimeoutMs / 1000);
  timeout.tv_nsec = static_cast<long>((kIpcTimeoutMs % 1000) * 1000000);
  if (TimerTimeout(CLOCK_MONOTONIC,
                   _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, nullptr,
                   &timeout, nullptr) == -1) {
    name_close(coid);
    return false;
  }
  const int result =
      MsgSend(coid, &request, sizeof(request), response, sizeof(*response));
  const int saved_errno = errno;
  name_close(coid);
  errno = saved_errno;
  return result == 0;
}

}  // namespace sentinelx
