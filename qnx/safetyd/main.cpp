#include <cstdio>
#include <cerrno>
#include <cstdlib>
#include <climits>

#include "ipc_server.h"

int main() {
  const char* configured_health_pid = std::getenv("SENTINELX_HEALTH_PID");
  const char* configured_recovery_pid =
      std::getenv("SENTINELX_RECOVERY_PID");
  if (configured_health_pid == nullptr || *configured_health_pid == '\0' ||
      configured_recovery_pid == nullptr ||
      *configured_recovery_pid == '\0') {
    std::fprintf(stderr,
                 "safetyd: SENTINELX_HEALTH_PID and "
                 "SENTINELX_RECOVERY_PID must identify trusted local "
                 "processes\n");
    return 2;
  }
  errno = 0;
  char* health_end = nullptr;
  const long health_pid = std::strtol(configured_health_pid, &health_end, 10);
  if (errno != 0 || health_end == configured_health_pid || *health_end != '\0' ||
      health_pid <= 0 || health_pid > INT_MAX) {
    std::fprintf(stderr, "safetyd: invalid SENTINELX_HEALTH_PID\n");
    return 2;
  }
  errno = 0;
  char* recovery_end = nullptr;
  const long recovery_pid =
      std::strtol(configured_recovery_pid, &recovery_end, 10);
  if (errno != 0 || recovery_end == configured_recovery_pid ||
      *recovery_end != '\0' || recovery_pid <= 0 || recovery_pid > INT_MAX ||
      recovery_pid == health_pid) {
    std::fprintf(stderr, "safetyd: invalid SENTINELX_RECOVERY_PID\n");
    return 2;
  }
  const int result = sentinelx::RunIpcServer(
      static_cast<int>(health_pid), static_cast<int>(recovery_pid));
  if (result != 0) {
    std::fprintf(stderr, "safetyd: IPC server stopped with error %d\n", result);
    return 1;
  }
  return 0;
}
