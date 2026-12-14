#include "robot_model.h"

#include <algorithm>
#include <cmath>

namespace sentinelx {
namespace {

constexpr double kObstacleXM = 3.0;
constexpr double kObstacleYM = 0.0;
constexpr double kObstacleRadiusM = 0.25;
constexpr double kRobotRadiusM = 0.25;
constexpr double kMaximumStepS = 1.0;

}  // namespace

RobotModel::RobotModel()
    : x_m_(0.0), y_m_(0.0), heading_rad_(0.0), monotonic_ms_(1000) {}

SensorSnapshot RobotModel::Snapshot() const {
  const double dx = kObstacleXM - x_m_;
  const double dy = kObstacleYM - y_m_;
  const double clearance =
      std::max(0.0, std::hypot(dx, dy) - kObstacleRadiusM - kRobotRadiusM);
  return {monotonic_ms_, clearance};
}

bool RobotModel::Advance(double linear_mps, double angular_rps,
                         double duration_s, std::uint64_t monotonic_ms) {
  if (!std::isfinite(linear_mps) || !std::isfinite(angular_rps) ||
      !std::isfinite(duration_s) || duration_s <= 0.0 ||
      duration_s > kMaximumStepS || monotonic_ms <= monotonic_ms_) {
    return false;
  }
  const double next_heading = heading_rad_ + angular_rps * duration_s;
  x_m_ += linear_mps * std::cos(next_heading) * duration_s;
  y_m_ += linear_mps * std::sin(next_heading) * duration_s;
  heading_rad_ = next_heading;
  monotonic_ms_ = monotonic_ms;
  return true;
}

double RobotModel::x_m() const { return x_m_; }

}  // namespace sentinelx
