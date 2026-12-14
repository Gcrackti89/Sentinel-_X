#ifndef SENTINELX_ROBOT_MODEL_H
#define SENTINELX_ROBOT_MODEL_H

#include <cstdint>

namespace sentinelx {

struct SensorSnapshot {
  std::uint64_t monotonic_ms;
  double minimum_obstacle_clearance_m;
};

class RobotModel {
 public:
  RobotModel();
  SensorSnapshot Snapshot() const;
  bool Advance(double linear_mps, double angular_rps, double duration_s,
               std::uint64_t monotonic_ms);
  double x_m() const;

 private:
  double x_m_;
  double y_m_;
  double heading_rad_;
  std::uint64_t monotonic_ms_;
};

}  // namespace sentinelx

#endif
