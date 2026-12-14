#include "../common/protocol.h"

#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace sentinelx {
namespace {

class Parser {
 public:
  Parser(const char* value, std::size_t size)
      : input_(value), size_(size), offset_(0) {}

  bool Parse(IpcRequest* request) {
    if (request == nullptr) return false;
    *request = IpcRequest{};
    SkipSpace();
    if (!Consume('{')) return false;
    bool first = true;
    std::uint32_t fields = 0;
    while (true) {
      SkipSpace();
      if (Consume('}')) break;
      if (!first && !Consume(',')) return false;
      first = false;
      SkipSpace();
      char key[24]{};
      if (!ParseString(key, sizeof(key)) || !ConsumeAfterSpace(':')) {
        return false;
      }
      SkipSpace();
      std::uint32_t bit = 0;
      if (std::strcmp(key, "version") == 0) {
        std::uint64_t value = 0;
        if (!ParseUnsigned(&value) || value != 1) return false;
        bit = 1U << 0;
      } else if (std::strcmp(key, "type") == 0) {
        char value[24]{};
        if (!ParseString(value, sizeof(value))) return false;
        if (std::strcmp(value, "proposal") == 0) {
          request->type = MessageType::Proposal;
        } else if (std::strcmp(value, "emergency_stop") == 0) {
          request->type = MessageType::EmergencyStop;
        } else if (std::strcmp(value, "gateway_ping") == 0) {
          request->type = MessageType::GatewayPing;
        } else {
          return false;
        }
        bit = 1U << 1;
      } else if (std::strcmp(key, "request_id") == 0) {
        if (!ParseString(request->request_id, sizeof(request->request_id))) {
          return false;
        }
        bit = 1U << 2;
      } else if (std::strcmp(key, "sequence") == 0) {
        if (!ParseUnsigned(&request->sequence)) return false;
        bit = 1U << 3;
      } else if (std::strcmp(key, "created_at_ms") == 0) {
        std::uint64_t value = 0;
        if (!ParseUnsigned(&value) || value > INT64_MAX) return false;
        request->created_at_ms = static_cast<std::int64_t>(value);
        bit = 1U << 4;
      } else if (std::strcmp(key, "expires_at_ms") == 0) {
        std::uint64_t value = 0;
        if (!ParseUnsigned(&value) || value > INT64_MAX) return false;
        request->expires_at_ms = static_cast<std::int64_t>(value);
        bit = 1U << 5;
      } else if (std::strcmp(key, "linear_mps") == 0) {
        if (!ParseFiniteDouble(&request->linear_mps)) return false;
        bit = 1U << 6;
      } else if (std::strcmp(key, "angular_rps") == 0) {
        if (!ParseFiniteDouble(&request->angular_rps)) return false;
        bit = 1U << 7;
      } else {
        return false;
      }
      if ((fields & bit) != 0) return false;
      fields |= bit;
    }
    SkipSpace();
    if (offset_ != size_) return false;
    const std::uint32_t common = (1U << 0) | (1U << 1) | (1U << 2) |
                                 (1U << 3) | (1U << 4);
    if ((fields & common) != common) return false;
    if (request->type == MessageType::Proposal) {
      const std::uint32_t motion = (1U << 5) | (1U << 6) | (1U << 7);
      return (fields & motion) == motion;
    }
    if (request->type == MessageType::GatewayPing) {
      if ((fields & ((1U << 5) | (1U << 6) | (1U << 7))) != 0 ||
          request->sequence != 0) {
        return false;
      }
      for (std::size_t i = 0; i < kRequestIdSize - 1; ++i) {
        const char value = request->request_id[i];
        if (!((value >= '0' && value <= '9') ||
              (value >= 'a' && value <= 'f'))) {
          return false;
        }
      }
      return request->request_id[kRequestIdSize - 1] == '\0';
    }
    return (fields & ((1U << 5) | (1U << 6) | (1U << 7))) == 0;
  }

 private:
  bool Consume(char expected) {
    if (offset_ >= size_ || input_[offset_] != expected) return false;
    ++offset_;
    return true;
  }

  bool ConsumeAfterSpace(char expected) {
    SkipSpace();
    return Consume(expected);
  }

  void SkipSpace() {
    while (offset_ < size_ &&
           (input_[offset_] == ' ' || input_[offset_] == '\t' ||
            input_[offset_] == '\r' || input_[offset_] == '\n')) {
      ++offset_;
    }
  }

  bool ParseString(char* output, std::size_t capacity) {
    if (!Consume('"') || capacity == 0) return false;
    std::size_t length = 0;
    while (offset_ < size_ && input_[offset_] != '"') {
      const unsigned char value =
          static_cast<unsigned char>(input_[offset_++]);
      if (value < 0x20 || value > 0x7e || value == '\\' ||
          length + 1 >= capacity) {
        return false;
      }
      output[length++] = static_cast<char>(value);
    }
    if (!Consume('"')) return false;
    output[length] = '\0';
    return true;
  }

  bool ParseUnsigned(std::uint64_t* value) {
    if (offset_ >= size_ || input_[offset_] < '0' || input_[offset_] > '9') {
      return false;
    }
    if (input_[offset_] == '0' && offset_ + 1 < size_ &&
        input_[offset_ + 1] >= '0' && input_[offset_ + 1] <= '9') {
      return false;
    }
    std::uint64_t parsed = 0;
    while (offset_ < size_ && input_[offset_] >= '0' &&
           input_[offset_] <= '9') {
      const std::uint64_t digit =
          static_cast<std::uint64_t>(input_[offset_++] - '0');
      if (parsed > (UINT64_MAX - digit) / 10) return false;
      parsed = parsed * 10 + digit;
    }
    *value = parsed;
    return true;
  }

  bool ParseFiniteDouble(double* value) {
    const std::size_t start = offset_;
    if (offset_ < size_ && input_[offset_] == '-') ++offset_;
    if (offset_ >= size_) return false;
    if (input_[offset_] == '0') {
      ++offset_;
      if (offset_ < size_ && input_[offset_] >= '0' &&
          input_[offset_] <= '9') {
        return false;
      }
    } else {
      if (input_[offset_] < '1' || input_[offset_] > '9') return false;
      while (offset_ < size_ && input_[offset_] >= '0' &&
             input_[offset_] <= '9') {
        ++offset_;
      }
    }
    if (offset_ < size_ && input_[offset_] == '.') {
      ++offset_;
      if (offset_ >= size_ || input_[offset_] < '0' ||
          input_[offset_] > '9') {
        return false;
      }
      while (offset_ < size_ && input_[offset_] >= '0' &&
             input_[offset_] <= '9') {
        ++offset_;
      }
    }
    if (offset_ < size_ &&
        (input_[offset_] == 'e' || input_[offset_] == 'E')) {
      ++offset_;
      if (offset_ < size_ &&
          (input_[offset_] == '+' || input_[offset_] == '-')) {
        ++offset_;
      }
      if (offset_ >= size_ || input_[offset_] < '0' ||
          input_[offset_] > '9') {
        return false;
      }
      while (offset_ < size_ && input_[offset_] >= '0' &&
             input_[offset_] <= '9') {
        ++offset_;
      }
    }
    const std::size_t length = offset_ - start;
    if (length == 0 || length >= 64) return false;
    char number[64]{};
    std::memcpy(number, input_ + start, length);
    errno = 0;
    char* end = nullptr;
    const double parsed = std::strtod(number, &end);
    if (errno != 0 || end != number + length || !std::isfinite(parsed)) {
      return false;
    }
    *value = parsed;
    return true;
  }

  const char* input_;
  std::size_t size_;
  std::size_t offset_;
};

}  // namespace

bool ParseProtocolFrame(const char* frame, std::size_t length,
                        IpcRequest* request) {
  if (frame == nullptr || request == nullptr || length == 0 || length > 1024) {
    return false;
  }
  return Parser(frame, length).Parse(request);
}

bool FormatDecisionFrame(const IpcResponse& response, char* output,
                         std::size_t capacity, std::size_t* written) {
  if (output == nullptr || written == nullptr || capacity == 0) return false;
  const char* decision = response.approved ? "approved" : "rejected";
  char sequence[21]{};
  std::size_t sequence_size = 0;
  std::uint64_t number = response.sequence;
  do {
    sequence[sequence_size++] = static_cast<char>('0' + (number % 10));
    number /= 10;
  } while (number != 0 && sequence_size < sizeof(sequence));
  for (std::size_t left = 0, right = sequence_size - 1; left < right;
       ++left, --right) {
    const char digit = sequence[left];
    sequence[left] = sequence[right];
    sequence[right] = digit;
  }

  std::size_t used = 0;
  const auto append = [&](const char* value, std::size_t length) {
    if (length > capacity - used) return false;
    std::memcpy(output + used, value, length);
    used += length;
    return true;
  };
  const auto append_literal = [&](const char* value) {
    return append(value, std::strlen(value));
  };
  bool safe_id = true;
  for (std::size_t i = 0; i < kRequestIdSize - 1; ++i) {
    const char value = response.request_id[i];
    if (!((value >= '0' && value <= '9') ||
          (value >= 'a' && value <= 'f'))) {
      safe_id = false;
      break;
    }
  }
  safe_id = safe_id && response.request_id[kRequestIdSize - 1] == '\0';
  const char* request_id = safe_id ? response.request_id : "";
  const char* state_name = "FAULT";
  switch (response.state) {
    case SafetyState::Normal:
      state_name = "NORMAL";
      break;
    case SafetyState::Caution:
      state_name = "CAUTION";
      break;
    case SafetyState::Stop:
      state_name = "STOP";
      break;
    case SafetyState::Fault:
      state_name = "FAULT";
      break;
  }
  if (!append_literal("{\"version\":1,\"type\":\"decision\",\"request_id\":\"") ||
      !append(request_id, std::strlen(request_id)) ||
      !append_literal("\",\"sequence\":")) {
    return false;
  }
  if (!append(sequence, sequence_size) ||
      !append_literal(",\"decision\":\"") ||
      !append_literal(decision) ||
      !append_literal("\",\"reason\":\"") ||
      !append_literal(RejectReasonName(response.reason)) ||
      !append_literal("\",\"state\":\"") ||
      !append_literal(state_name) ||
      !append_literal("\"}\n")) {
    return false;
  }
  *written = used;
  return true;
}

bool FormatGatewayPongFrame(const IpcRequest& request, char* output,
                            std::size_t capacity, std::size_t* written) {
  if (output == nullptr || written == nullptr || capacity == 0 ||
      request.type != MessageType::GatewayPing || request.sequence != 0) {
    return false;
  }
  for (std::size_t i = 0; i < kRequestIdSize - 1; ++i) {
    const char value = request.request_id[i];
    if (!((value >= '0' && value <= '9') ||
          (value >= 'a' && value <= 'f'))) {
      return false;
    }
  }
  if (request.request_id[kRequestIdSize - 1] != '\0') return false;
  const int count = std::snprintf(
      output, capacity,
      "{\"version\":1,\"type\":\"gateway_pong\",\"request_id\":\"%s\","
      "\"sequence\":0,\"status\":\"alive\"}\n",
      request.request_id);
  if (count < 0 || static_cast<std::size_t>(count) >= capacity) return false;
  *written = static_cast<std::size_t>(count);
  return true;
}

const char* RejectReasonName(RejectReason reason) {
  switch (reason) {
    case RejectReason::None:
      return "validated";
    case RejectReason::Malformed:
      return "malformed";
    case RejectReason::StaleSequence:
      return "stale_sequence";
    case RejectReason::DuplicateRequestId:
      return "duplicate_request_id";
    case RejectReason::Stale:
      return "stale";
    case RejectReason::Expired:
      return "expired";
    case RejectReason::FutureDated:
      return "future_dated";
    case RejectReason::LinearLimit:
      return "linear_limit";
    case RejectReason::AngularLimit:
      return "angular_limit";
    case RejectReason::InvalidClock:
      return "clock_unavailable";
    case RejectReason::Watchdog:
      return "watchdog_expired";
    case RejectReason::FaultLatched:
      return "fault_latched";
    case RejectReason::EmergencyStopLatched:
      return "emergency_stop_latched";
    case RejectReason::SensorStale:
      return "sensor_stale";
    case RejectReason::UnsafeClearance:
      return "unsafe_clearance";
    case RejectReason::UnauthorizedHealthSource:
      return "unauthorized_health_source";
    case RejectReason::AccelerationLimit:
      return "acceleration_limit";
    case RejectReason::CautionSpeedLimit:
      return "caution_speed_limit";
    case RejectReason::RecoveryDenied:
      return "recovery_denied";
    case RejectReason::StopLatched:
      return "stop_latched";
    case RejectReason::AgentTimeout:
      return "agent_timeout";
  }
  return "malformed";
}

}  // namespace sentinelx
