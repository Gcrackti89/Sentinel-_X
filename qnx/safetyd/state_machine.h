#ifndef SENTINELX_STATE_MACHINE_H
#define SENTINELX_STATE_MACHINE_H

#include "../common/messages.h"

namespace sentinelx {

class SafetyStateMachine {
 public:
  SafetyStateMachine();
  SafetyState state() const;
  bool CanMove() const;
  bool IsEmergencyStopLatched() const;
  void MarkCaution();
  void MarkHealthy(bool caution);
  void LatchStop();
  void MarkFault();
  void LatchEmergencyStop();
  bool Recover(bool locally_authorized, bool health_ok);
  bool ResetEmergencyStop(bool locally_authorized, bool health_ok);

 private:
  SafetyState state_;
  bool stop_latched_;
  bool fault_latched_;
  bool emergency_stop_latched_;
};

}  // namespace sentinelx

#endif
