#include <cstdio>

#include "tcp_server.h"

int main() {
  const int result = sentinelx::RunTcpGateway();
  std::fprintf(stderr, "gateway exited with error %d\n", result);
  return result;
}
