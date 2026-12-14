#ifndef SENTINELX_WATCHDOG_H
#define SENTINELX_WATCHDOG_H

#include <cstdint>

namespace sentinelx {

class Watchdog {
 public:
  explicit Watchdog(std::uint64_t timeout_ms);
  void Feed(std::uint64_t monotonic_now_ms);
  bool Expired(std::uint64_t monotonic_now_ms) const;

 private:
  const std::uint64_t timeout_ms_;
  std::uint64_t last_feed_ms_;
  bool initialized_;
};

}  // namespace sentinelx

#endif
