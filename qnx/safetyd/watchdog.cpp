#include "watchdog.h"

namespace sentinelx {

Watchdog::Watchdog(std::uint64_t timeout_ms)
    : timeout_ms_(timeout_ms), last_feed_ms_(0), initialized_(false) {}

void Watchdog::Feed(std::uint64_t monotonic_now_ms) {
  last_feed_ms_ = monotonic_now_ms;
  initialized_ = true;
}

bool Watchdog::Expired(std::uint64_t monotonic_now_ms) const {
  return initialized_ &&
         (monotonic_now_ms < last_feed_ms_ ||
          monotonic_now_ms - last_feed_ms_ >= timeout_ms_);
}

}  // namespace sentinelx
