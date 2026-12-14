#include <cassert>
#include <cmath>
#include <cstring>

#include "../common/messages.h"
#include "../common/protocol.h"
#include "../safetyd/fault_manager.h"
#include "../safetyd/state_machine.h"
#include "../safetyd/supervisor.h"
#include "../safetyd/validator.h"
#include "../safetyd/watchdog.h"
#include "../simulator/robot_model.h"

namespace {

sentinelx::IpcRequest Proposal(std::uint64_t sequence, const char* request_id,
                               std::int64_t created_at_ms = 100000,
                               double linear_mps = 0.1,
                               double angular_rps = 0.0) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Proposal;
  std::strncpy(request.request_id, request_id,
               sentinelx::kRequestIdSize - 1);
  request.sequence = sequence;
  request.created_at_ms = created_at_ms;
  request.expires_at_ms = created_at_ms + 500;
  request.linear_mps = linear_mps;
  request.angular_rps = angular_rps;
  return request;
}

sentinelx::IpcRequest Heartbeat(std::uint64_t sensor_monotonic_ms,
                                double clearance_m = 2.0) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::HealthHeartbeat;
  std::memcpy(request.request_id, "abcdef0123456789abcdef0123456789",
              sentinelx::kRequestIdSize);
  request.sequence = sensor_monotonic_ms;
  request.sensor_monotonic_ms = sensor_monotonic_ms;
  request.minimum_obstacle_clearance_m = clearance_m;
  return request;
}

sentinelx::IpcRequest EmergencyStop() {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::EmergencyStop;
  std::memcpy(request.request_id, "abcdef0123456789abcdef0123456789",
              sentinelx::kRequestIdSize);
  request.sequence = 1;
  request.created_at_ms = 100000;
  return request;
}

sentinelx::IpcRequest Recovery(std::uint64_t sequence,
                               const char* request_id,
                               std::int64_t created_at_ms = 100100) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::Recovery;
  std::strncpy(request.request_id, request_id,
               sentinelx::kRequestIdSize - 1);
  request.sequence = sequence;
  request.created_at_ms = created_at_ms;
  request.expires_at_ms = created_at_ms + 500;
  return request;
}

sentinelx::IpcRequest EmergencyStopReset(
    std::uint64_t sequence, const char* request_id,
    std::int64_t created_at_ms = 100100) {
  sentinelx::IpcRequest request{};
  request.type = sentinelx::MessageType::EmergencyStopReset;
  std::strncpy(request.request_id, request_id,
               sentinelx::kRequestIdSize - 1);
  request.sequence = sequence;
  request.created_at_ms = created_at_ms;
  request.expires_at_ms = created_at_ms + 500;
  return request;
}

void StartSupervisor(sentinelx::SafetySupervisor& supervisor,
                     std::uint64_t sensor_monotonic_ms,
                     double clearance_m = 2.0) {
  const std::int64_t realtime_ms =
      100000 + static_cast<std::int64_t>(sensor_monotonic_ms - 1000);
  const auto heartbeat = Heartbeat(sensor_monotonic_ms, clearance_m);
  const auto heartbeat_response =
      supervisor.Process(heartbeat, realtime_ms, sensor_monotonic_ms);
  assert(heartbeat_response.approved == 1);
  auto recovery =
      Recovery(1, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", realtime_ms);
  const auto recovery_response =
      supervisor.Process(recovery, realtime_ms + 1,
                         sensor_monotonic_ms + 1, true);
  assert(recovery_response.approved == 1);
}

void TestValidator() {
  sentinelx::CommandValidator validator;
  validator.SetMotionBaseline(1000);
  auto valid = Proposal(1, "0123456789abcdef0123456789abcdef", 100000,
                        0.2);
  assert(validator.Validate(valid, 100100, 1300) ==
         sentinelx::RejectReason::None);
  validator.CommitAccepted(valid, 1300);

  auto duplicate_id = Proposal(2, "0123456789abcdef0123456789abcdef");
  assert(validator.Validate(duplicate_id, 100150, 1400) ==
         sentinelx::RejectReason::DuplicateRequestId);
  auto duplicate_sequence = Proposal(1, "1123456789abcdef0123456789abcdef");
  assert(validator.Validate(duplicate_sequence, 100150, 1400) ==
         sentinelx::RejectReason::StaleSequence);

  auto too_fast = Proposal(2, "2123456789abcdef0123456789abcdef",
                           100100, 1.01);
  assert(validator.Validate(too_fast, 100150, 1400) ==
         sentinelx::RejectReason::LinearLimit);
  assert(validator.Validate(too_fast, 100150, 1400) ==
         sentinelx::RejectReason::LinearLimit);
  auto excessive_acceleration =
      Proposal(2, "3123456789abcdef0123456789abcdef", 100100, 0.5);
  assert(validator.Validate(excessive_acceleration, 100150, 1310) ==
         sentinelx::RejectReason::AccelerationLimit);

  auto non_finite = Proposal(2, "4123456789abcdef0123456789abcdef");
  non_finite.angular_rps = std::nan("");
  assert(validator.Validate(non_finite, 100150, 1400) ==
         sentinelx::RejectReason::Malformed);
  auto excessive_angular =
      Proposal(2, "5123456789abcdef0123456789abcdef", 100100, 0.2, 1.6);
  assert(validator.Validate(excessive_angular, 100150, 1400) ==
         sentinelx::RejectReason::AngularLimit);
  auto expired = Proposal(2, "6123456789abcdef0123456789abcdef");
  assert(validator.Validate(expired, 100500, 1400) ==
         sentinelx::RejectReason::Expired);
  auto stale = Proposal(2, "7123456789abcdef0123456789abcdef", 99900);
  assert(validator.Validate(stale, 100500, 1400) ==
         sentinelx::RejectReason::Stale);
  auto future = Proposal(2, "8123456789abcdef0123456789abcdef", 101200);
  assert(validator.Validate(future, 100100, 1400) ==
         sentinelx::RejectReason::FutureDated);

  auto recovery = Recovery(2, "9123456789abcdef0123456789abcdef");
  assert(validator.ValidateRecovery(recovery, 100200) ==
         sentinelx::RejectReason::None);
  assert(validator.ValidateRecovery(recovery, 100600) ==
         sentinelx::RejectReason::Expired);
  assert(validator.ValidateEmergencyStopReset(recovery, 100200) ==
         sentinelx::RejectReason::Malformed);
  auto estop_reset =
      EmergencyStopReset(2, "9123456789abcdef0123456789abcdef");
  assert(validator.ValidateEmergencyStopReset(estop_reset, 100200) ==
         sentinelx::RejectReason::None);
  assert(validator.ValidateEmergencyStopReset(estop_reset, 100600) ==
         sentinelx::RejectReason::Expired);
  assert(validator.ValidateRecovery(estop_reset, 100200) ==
         sentinelx::RejectReason::Malformed);
}

void TestStateAndWatchdog() {
  sentinelx::SafetyStateMachine state;
  assert(state.state() == sentinelx::SafetyState::Stop);
  assert(!state.CanMove());
  state.MarkHealthy(false);
  assert(state.state() == sentinelx::SafetyState::Stop);
  assert(!state.CanMove());
  assert(state.Recover(true, true));
  assert(state.state() == sentinelx::SafetyState::Normal);
  assert(state.CanMove());
  state.MarkCaution();
  assert(state.state() == sentinelx::SafetyState::Caution);
  assert(state.CanMove());

  state.LatchEmergencyStop();
  assert(state.state() == sentinelx::SafetyState::Stop);
  assert(state.IsEmergencyStopLatched());
  state.MarkHealthy(false);
  assert(!state.CanMove());
  assert(!state.Recover(false, true));
  assert(!state.Recover(true, false));
  assert(!state.Recover(true, true));
  assert(!state.CanMove());
  assert(state.IsEmergencyStopLatched());
  assert(!state.ResetEmergencyStop(false, true));
  assert(!state.ResetEmergencyStop(true, false));
  assert(state.ResetEmergencyStop(true, true));
  assert(state.CanMove());
  assert(!state.IsEmergencyStopLatched());

  state.MarkFault();
  assert(state.state() == sentinelx::SafetyState::Fault);
  assert(!state.Recover(true, false));
  assert(state.Recover(true, true));
  assert(state.state() == sentinelx::SafetyState::Normal);

  sentinelx::Watchdog watchdog(200);
  assert(!watchdog.Expired(100));
  watchdog.Feed(100);
  assert(!watchdog.Expired(299));
  assert(watchdog.Expired(300));
  assert(watchdog.Expired(99));
}

void TestSupervisorValidationAndCaution() {
  sentinelx::SafetySupervisor supervisor;
  StartSupervisor(supervisor, 1000);
  sentinelx::IpcResponse response{};
  assert(supervisor.state() == sentinelx::SafetyState::Normal);

  auto proposal = Proposal(2, "0123456789abcdef0123456789abcdef");
  response = supervisor.Process(proposal, 100100, 1150);
  assert(response.approved == 1);

  auto duplicate = Proposal(3, "0123456789abcdef0123456789abcdef");
  response = supervisor.Process(duplicate, 100150, 1200);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::DuplicateRequestId);

  auto unsafe_velocity =
      Proposal(3, "1123456789abcdef0123456789abcdef", 100100, 1.01);
  response = supervisor.Process(unsafe_velocity, 100150, 1200);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::LinearLimit);

  sentinelx::SafetySupervisor caution_supervisor;
  StartSupervisor(caution_supervisor, 1000, 0.8);
  auto heartbeat = Heartbeat(1300, 0.8);
  caution_supervisor.Process(heartbeat, 100300, 1300);
  assert(caution_supervisor.state() == sentinelx::SafetyState::Caution);
  proposal = Proposal(2, "2123456789abcdef0123456789abcdef", 100000, 0.3);
  response = caution_supervisor.Process(proposal, 100400, 1400);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::CautionSpeedLimit);
  assert(caution_supervisor.state() == sentinelx::SafetyState::Caution);
}

void TestCloseObstacleAndStaleSensor() {
  sentinelx::SafetySupervisor close_obstacle_supervisor;
  StartSupervisor(close_obstacle_supervisor, 1000, 0.27);
  auto proposal = Proposal(2, "3123456789abcdef0123456789abcdef");
  auto response =
      close_obstacle_supervisor.Process(proposal, 100100, 1200);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::UnsafeClearance);
  assert(close_obstacle_supervisor.state() == sentinelx::SafetyState::Stop);

  sentinelx::SafetySupervisor stale_sensor_supervisor;
  StartSupervisor(stale_sensor_supervisor, 1000);
  proposal = Proposal(2, "4123456789abcdef0123456789abcdef");
  response = stale_sensor_supervisor.Process(proposal, 100252, 1252);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::SensorStale);
  assert(stale_sensor_supervisor.state() == sentinelx::SafetyState::Stop);
}

void TestWatchdogEmergencyStopAndRecovery() {
  sentinelx::SafetySupervisor watchdog_supervisor;
  StartSupervisor(watchdog_supervisor, 1000);
  watchdog_supervisor.WatchdogTick(3001);
  assert(watchdog_supervisor.state() == sentinelx::SafetyState::Stop);
  auto heartbeat = Heartbeat(3100);
  watchdog_supervisor.Process(heartbeat, 102100, 3100);
  assert(watchdog_supervisor.state() == sentinelx::SafetyState::Stop);
  auto recovery = Recovery(2, "5123456789abcdef0123456789abcdef",
                          102100);
  auto response =
      watchdog_supervisor.Process(recovery, 102200, 3200, true);
  assert(response.approved == 1);
  assert(watchdog_supervisor.CanMove());

  sentinelx::SafetySupervisor estop_supervisor;
  StartSupervisor(estop_supervisor, 1000);
  auto stop = EmergencyStop();
  stop.sequence = 2;
  response = estop_supervisor.Process(stop, 100100, 1100);
  assert(response.approved == 1);
  assert(response.state == sentinelx::SafetyState::Stop);

  heartbeat = Heartbeat(1200);
  estop_supervisor.Process(heartbeat, 100200, 1200);
  assert(estop_supervisor.state() == sentinelx::SafetyState::Stop);
  auto proposal = Proposal(1, "6123456789abcdef0123456789abcdef");
  response = estop_supervisor.Process(proposal, 100200, 1200);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::EmergencyStopLatched);

  recovery = Recovery(3, "7123456789abcdef0123456789abcdef",
                      100200);
  response = estop_supervisor.Process(recovery, 100300, 1300, false);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::RecoveryDenied);
  response = estop_supervisor.Process(recovery, 100300, 1300, true);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::EmergencyStopLatched);
  assert(estop_supervisor.state() == sentinelx::SafetyState::Stop);
  assert(!estop_supervisor.CanMove());

  auto estop_reset =
      EmergencyStopReset(3, "7123456789abcdef0123456789abcdef", 100200);
  response = estop_supervisor.Process(estop_reset, 100300, 1300, false);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::RecoveryDenied);
  response = estop_supervisor.Process(estop_reset, 100300, 1300, true);
  assert(response.approved == 1);
  assert(estop_supervisor.state() == sentinelx::SafetyState::Normal);

  heartbeat = Heartbeat(1400);
  estop_supervisor.Process(heartbeat, 100400, 1400);
  proposal = Proposal(4, "8123456789abcdef0123456789abcdef",
                      100400, 0.1);
  response = estop_supervisor.Process(proposal, 100500, 1500);
  assert(response.approved == 1);

  sentinelx::SafetySupervisor fault_supervisor;
  StartSupervisor(fault_supervisor, 1000);
  fault_supervisor.RecordInternalError(1100);
  assert(fault_supervisor.state() == sentinelx::SafetyState::Fault);
  heartbeat = Heartbeat(1200);
  fault_supervisor.Process(heartbeat, 100200, 1200);
  assert(fault_supervisor.state() == sentinelx::SafetyState::Fault);
  recovery = Recovery(2, "9123456789abcdef0123456789abcdef",
                      100200);
  response = fault_supervisor.Process(recovery, 100300, 1300, true);
  assert(response.approved == 1);
  assert(fault_supervisor.state() == sentinelx::SafetyState::Normal);
}

void TestAgentProposalTimeout() {
  sentinelx::SafetySupervisor supervisor;
  StartSupervisor(supervisor, 1000);
  auto heartbeat = Heartbeat(2900);
  supervisor.Process(heartbeat, 101900, 2900);
  supervisor.WatchdogTick(3002);
  assert(supervisor.state() == sentinelx::SafetyState::Stop);

  auto proposal = Proposal(2, "0123456789abcdef0123456789abcdef",
                           101900);
  auto response = supervisor.Process(proposal, 101901, 3003);
  assert(response.approved == 0);
  assert(response.reason == sentinelx::RejectReason::AgentTimeout);

  auto recovery = Recovery(2, "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                           101900);
  response = supervisor.Process(recovery, 101901, 3003, true);
  assert(response.approved == 1);
  heartbeat = Heartbeat(3100);
  supervisor.Process(heartbeat, 102100, 3100);
  proposal = Proposal(3, "1123456789abcdef0123456789abcdef",
                      102100, 0.1);
  response = supervisor.Process(proposal, 102200, 3200);
  assert(response.approved == 1);
}

void TestProtocolParser() {
  const char frame[] =
      "{\"version\":1,\"type\":\"proposal\","
      "\"request_id\":\"0123456789abcdef0123456789abcdef\","
      "\"sequence\":2,\"created_at_ms\":100000,"
      "\"expires_at_ms\":100500,\"linear_mps\":0.2,"
      "\"angular_rps\":-0.1}";
  sentinelx::IpcRequest request{};
  assert(sentinelx::ParseProtocolFrame(frame, sizeof(frame) - 1, &request));
  assert(request.sequence == 2);
  assert(request.type == sentinelx::MessageType::Proposal);

  const char ping[] =
      "{\"version\":1,\"type\":\"gateway_ping\","
      "\"request_id\":\"0123456789abcdef0123456789abcdef\","
      "\"sequence\":0,\"created_at_ms\":100000}";
  assert(sentinelx::ParseProtocolFrame(ping, sizeof(ping) - 1, &request));
  assert(request.type == sentinelx::MessageType::GatewayPing);
  char pong[256]{};
  std::size_t written = 0;
  assert(sentinelx::FormatGatewayPongFrame(request, pong, sizeof(pong),
                                           &written));
  assert(std::strstr(pong, "\"type\":\"gateway_pong\"") != nullptr);
  assert(std::strstr(pong, "\"status\":\"alive\"") != nullptr);
  const char malformed_ping[] =
      "{\"version\":1,\"type\":\"gateway_ping\","
      "\"request_id\":\"invalid\","
      "\"sequence\":0,\"created_at_ms\":100000}";
  assert(!sentinelx::ParseProtocolFrame(
      malformed_ping, sizeof(malformed_ping) - 1, &request));
  assert(sentinelx::ParseProtocolFrame(frame, sizeof(frame) - 1, &request));

  sentinelx::IpcResponse decision{};
  decision.approved = 0;
  decision.sequence = request.sequence;
  decision.reason = sentinelx::RejectReason::AccelerationLimit;
  std::strncpy(decision.request_id, request.request_id,
               sentinelx::kRequestIdSize - 1);
  char output[256]{};
  written = 0;
  assert(sentinelx::FormatDecisionFrame(decision, output, sizeof(output),
                                        &written));
  assert(std::strstr(output, "\"sequence\":2") != nullptr);
  assert(std::strstr(output, "\"decision\":\"rejected\"") != nullptr);
  assert(std::strstr(output, "\"reason\":\"acceleration_limit\"") !=
         nullptr);
  assert(std::strstr(output, "\"state\":\"NORMAL\"") != nullptr);
  assert(written > 0);

  const char invalid[] =
      "{\"version\":1,\"type\":\"proposal\","
      "\"request_id\":\"0123456789abcdef0123456789abcdef\","
      "\"sequence\":2,\"created_at_ms\":100000,"
      "\"expires_at_ms\":100500,\"linear_mps\":+0.2,"
      "\"angular_rps\":0}";
  const char not_json[] = "{";
  const char nan_value[] =
      "{\"version\":1,\"type\":\"proposal\","
      "\"request_id\":\"0123456789abcdef0123456789abcdef\","
      "\"sequence\":2,\"created_at_ms\":100000,"
      "\"expires_at_ms\":100500,\"linear_mps\":NaN,"
      "\"angular_rps\":0}";
  assert(!sentinelx::ParseProtocolFrame(invalid, sizeof(invalid) - 1,
                                        &request));
  assert(!sentinelx::ParseProtocolFrame(not_json, sizeof(not_json) - 1,
                                        &request));
  assert(!sentinelx::ParseProtocolFrame(nan_value, sizeof(nan_value) - 1,
                                        &request));
  assert(!sentinelx::ParseProtocolFrame(frame, 1025, &request));
}

void TestRobotModel() {
  sentinelx::RobotModel robot;
  const auto initial = robot.Snapshot();
  assert(initial.monotonic_ms == 1000);
  assert(initial.minimum_obstacle_clearance_m > 2.0);
  assert(robot.Advance(0.1, 0.0, 0.25, 1250));
  const auto moved = robot.Snapshot();
  assert(moved.monotonic_ms == 1250);
  assert(robot.x_m() > 0.0);
  assert(moved.minimum_obstacle_clearance_m <
         initial.minimum_obstacle_clearance_m);
  assert(!robot.Advance(0.1, 0.0, 0.0, 1500));
  assert(!robot.Advance(0.1, 0.0, 0.25, 1200));
}

}  // namespace

int main() {
  TestValidator();
  TestStateAndWatchdog();
  TestSupervisorValidationAndCaution();
  TestCloseObstacleAndStaleSensor();
  TestWatchdogEmergencyStopAndRecovery();
  TestAgentProposalTimeout();
  TestProtocolParser();
  TestRobotModel();
  return 0;
}
