#ifndef SENTINELX_IPC_CLIENT_H
#define SENTINELX_IPC_CLIENT_H

#include "../common/messages.h"

namespace sentinelx {

bool ForwardToSupervisor(const IpcRequest& request, IpcResponse* response);

}  // namespace sentinelx

#endif
