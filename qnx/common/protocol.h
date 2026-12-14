#ifndef SENTINELX_PROTOCOL_H
#define SENTINELX_PROTOCOL_H

#include <cstddef>

#include "messages.h"

namespace sentinelx {

// Parses one already-bounded JSON object into a fixed-size IPC message.
bool ParseProtocolFrame(const char* frame, std::size_t length,
                        IpcRequest* request);

// Formats a fixed-size decision response as one bounded JSON line.
bool FormatDecisionFrame(const IpcResponse& response, char* output,
                         std::size_t capacity, std::size_t* written);

// Answers a transport-level ping without sending an IPC message to safetyd.
bool FormatGatewayPongFrame(const IpcRequest& request, char* output,
                            std::size_t capacity, std::size_t* written);

const char* RejectReasonName(RejectReason reason);

}  // namespace sentinelx

#endif
