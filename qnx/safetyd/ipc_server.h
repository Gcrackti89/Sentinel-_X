#ifndef SENTINELX_IPC_SERVER_H
#define SENTINELX_IPC_SERVER_H

namespace sentinelx {

int RunIpcServer(int trusted_health_pid, int trusted_recovery_pid);

}  // namespace sentinelx

#endif
