#include "tcp_server.h"

#include <cerrno>
#include <cstdio>
#include <cstring>
#include <ctime>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include "../common/config.h"
#include "../common/protocol.h"
#include "ipc_client.h"

namespace sentinelx {
namespace {

struct ListenerConfig {
  int port;
  int priority;
  bool emergency_stop_only;
  int listener;
};

int CreateListener(int port) {
  const int fd = socket(AF_INET, SOCK_STREAM, 0);
  if (fd == -1) return -1;
  int enabled = 1;
  if (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &enabled, sizeof(enabled)) ==
      -1) {
    close(fd);
    return -1;
  }
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_addr.s_addr = htonl(INADDR_ANY);
  address.sin_port = htons(static_cast<std::uint16_t>(port));
  if (bind(fd, reinterpret_cast<sockaddr*>(&address), sizeof(address)) == -1 ||
      listen(fd, 4) == -1) {
    close(fd);
    return -1;
  }
  return fd;
}

bool ReadFrame(int fd, char* frame, std::size_t capacity,
               std::size_t* length) {
  if (frame == nullptr || length == nullptr || capacity < 2) return false;
  timeval timeout{};
  timeout.tv_sec = 0;
  timeout.tv_usec = 250000;
  if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ==
      -1) {
    return false;
  }
  std::size_t used = 0;
  struct timespec start{};
  if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) return false;
  while (used + 1 < capacity) {
    struct timespec current{};
    if (clock_gettime(CLOCK_MONOTONIC, &current) != 0) return false;
    const std::int64_t elapsed_ms =
        static_cast<std::int64_t>(current.tv_sec - start.tv_sec) * 1000 +
        (current.tv_nsec - start.tv_nsec) / 1000000;
    if (elapsed_ms > 250) return false;
    char value = '\0';
    const ssize_t count = recv(fd, &value, 1, 0);
    if (count != 1) return false;
    if (clock_gettime(CLOCK_MONOTONIC, &current) != 0) return false;
    const std::int64_t elapsed_after_read_ms =
        static_cast<std::int64_t>(current.tv_sec - start.tv_sec) * 1000 +
        (current.tv_nsec - start.tv_nsec) / 1000000;
    if (elapsed_after_read_ms > 250) return false;
    if (value == '\n') {
      frame[used] = '\0';
      *length = used;
      return used + 1 <= kMaxFrameBytes;
    }
    if (value == '\r' || value == '\0') return false;
    frame[used++] = value;
  }
  return false;
}

bool SendAll(int fd, const char* data, std::size_t length) {
  std::size_t sent = 0;
  while (sent < length) {
    const ssize_t count = send(fd, data + sent, length - sent, 0);
    if (count <= 0) return false;
    sent += static_cast<std::size_t>(count);
  }
  return true;
}

void HandleClient(int fd, bool emergency_stop_only) {
  timeval send_timeout{};
  send_timeout.tv_sec = 0;
  send_timeout.tv_usec = 250000;
  if (setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &send_timeout,
                 sizeof(send_timeout)) == -1) {
    return;
  }
  char frame[kMaxFrameBytes]{};
  std::size_t length = 0;
  IpcRequest request{};
  IpcResponse response{};
  const bool parsed = ReadFrame(fd, frame, sizeof(frame), &length) &&
                      ParseProtocolFrame(frame, length, &request);
  if (parsed && !emergency_stop_only &&
      request.type == MessageType::GatewayPing) {
    char output[kMaxFrameBytes]{};
    std::size_t output_length = 0;
    if (FormatGatewayPongFrame(request, output, sizeof(output), &output_length)) {
      SendAll(fd, output, output_length);
    }
    return;
  }
  if (!parsed ||
      (emergency_stop_only && request.type != MessageType::EmergencyStop) ||
      (!emergency_stop_only && request.type != MessageType::Proposal)) {
    response.reason = RejectReason::Malformed;
  } else if (!ForwardToSupervisor(request, &response)) {
    return;
  }
  char output[kMaxFrameBytes]{};
  std::size_t output_length = 0;
  if (FormatDecisionFrame(response, output, sizeof(output), &output_length)) {
    SendAll(fd, output, output_length);
  }
}

void* ListenerThread(void* value) {
  const ListenerConfig config = *static_cast<ListenerConfig*>(value);
  for (;;) {
    const int client = accept(config.listener, nullptr, nullptr);
    if (client == -1) {
      if (errno == EINTR) continue;
      return nullptr;
    }
    HandleClient(client, config.emergency_stop_only);
    shutdown(client, SHUT_RDWR);
    close(client);
  }
}

bool StartListener(pthread_t* thread, ListenerConfig* config) {
  pthread_attr_t attributes;
  if (pthread_attr_init(&attributes) != 0) return false;
  sched_param parameters{};
  parameters.sched_priority = config->priority;
  const int max_priority = sched_get_priority_max(SCHED_FIFO);
  bool valid = max_priority >= config->priority;
  valid = valid &&
          pthread_attr_setschedpolicy(&attributes, SCHED_FIFO) == 0;
  valid = valid &&
          pthread_attr_setschedparam(&attributes, &parameters) == 0;
  valid = valid &&
          pthread_attr_setinheritsched(&attributes, PTHREAD_EXPLICIT_SCHED) ==
              0;
  const int result =
      valid ? pthread_create(thread, &attributes, ListenerThread, config) : -1;
  pthread_attr_destroy(&attributes);
  return result == 0;
}

}  // namespace

int RunTcpGateway() {
  if (signal(SIGPIPE, SIG_IGN) == SIG_ERR) {
    std::fprintf(stderr, "gateway: failed to configure broken-pipe handling\n");
    return 1;
  }
  const int normal_socket = CreateListener(kNormalTcpPort);
  if (normal_socket == -1) {
    std::fprintf(stderr, "gateway: normal listener bind failed\n");
    return 1;
  }
  const int urgent_socket = CreateListener(kEmergencyStopTcpPort);
  if (urgent_socket == -1) {
    std::fprintf(stderr, "gateway: priority E-stop listener bind failed\n");
    close(normal_socket);
    return 1;
  }
  ListenerConfig normal{kNormalTcpPort, kNormalGatewayPriority, false,
                        normal_socket};
  ListenerConfig urgent{kEmergencyStopTcpPort,
                        kEmergencyStopGatewayPriority, true, urgent_socket};
  pthread_t normal_thread;
  pthread_t urgent_thread;
  if (!StartListener(&urgent_thread, &urgent)) {
    std::fprintf(stderr,
                 "gateway: priority E-stop listener startup failed; "
                 "gateway stopping\n");
    close(normal_socket);
    close(urgent_socket);
    return 1;
  }
  if (!StartListener(&normal_thread, &normal)) {
    std::fprintf(stderr, "gateway: normal listener startup failed\n");
    shutdown(urgent_socket, SHUT_RDWR);
    close(normal_socket);
    close(urgent_socket);
    return 1;
  }
  pthread_join(urgent_thread, nullptr);
  std::fprintf(stderr,
               "gateway: priority E-stop listener exited; gateway stopping\n");
  return 1;
}

}  // namespace sentinelx
