import math
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    transport: str = "mock"
    qnx_host: str = "127.0.0.1"
    qnx_port: int = 8765
    qnx_estop_port: int = 8766
    gateway_timeout_s: float = 0.25
    gateway_heartbeat_interval_s: float = 1.0
    agent_timeout_s: float = 0.2
    max_frame_bytes: int = 1024
    max_linear_mps: float = 1.0
    max_angular_rps: float = 1.5
    max_command_age_ms: int = 500
    max_clock_skew_ms: int = 1000
    max_sensor_age_ms: int = 250
    max_sensor_range_m: float = 50.0
    minimum_clearance_m: float = 0.25
    assumed_deceleration_mps2: float = 0.8
    max_actuation_delay_s: float = 0.2
    watchdog_timeout_s: float = 2.0
    log_level: str = "INFO"
    log_format: str = "text"
    control_token: str = ""
    control_request_max_age_s: float = 30.0

    def __post_init__(self) -> None:
        if self.transport not in {"mock", "qnx"}:
            raise ValueError("transport must be 'mock' or 'qnx'")
        if self.log_level.upper() not in {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }:
            raise ValueError(
                "log level must be DEBUG, INFO, WARNING, ERROR, or CRITICAL"
            )
        if self.log_format not in {"text", "json"}:
            raise ValueError("log format must be 'text' or 'json'")
        if not 1 <= self.qnx_port <= 65535 or not 1 <= self.qnx_estop_port <= 65535:
            raise ValueError("QNX gateway ports must be between 1 and 65535")
        if self.qnx_port == self.qnx_estop_port:
            raise ValueError("normal and emergency-stop ports must be different")
        if not 0 < self.gateway_timeout_s <= 10:
            raise ValueError("gateway timeout must be in (0, 10] seconds")
        if not 0 < self.gateway_heartbeat_interval_s <= 60:
            raise ValueError("gateway heartbeat interval must be in (0, 60] seconds")
        if not 0 < self.agent_timeout_s <= 10:
            raise ValueError("agent timeout must be in (0, 10] seconds")
        if not 128 <= self.max_frame_bytes <= 1024:
            raise ValueError("max_frame_bytes must be between 128 and 1024")
        finite_values = (
            self.gateway_timeout_s,
            self.gateway_heartbeat_interval_s,
            self.agent_timeout_s,
            self.max_linear_mps,
            self.max_angular_rps,
            self.max_sensor_range_m,
            self.minimum_clearance_m,
            self.assumed_deceleration_mps2,
            self.max_actuation_delay_s,
            self.watchdog_timeout_s,
        )
        if not all(math.isfinite(value) for value in finite_values):
            raise ValueError("configuration values must be finite")
        if self.max_linear_mps <= 0 or self.max_angular_rps <= 0:
            raise ValueError("velocity limits must be positive")
        if self.max_linear_mps > 1.0 or self.max_angular_rps > 1.5:
            raise ValueError(
                "velocity limits must not exceed protocol v1 limits "
                "(1.0 m/s linear, 1.5 rad/s angular)"
            )
        if self.max_command_age_ms <= 0 or self.max_sensor_age_ms <= 0:
            raise ValueError("command and sensor ages must be positive")
        if self.max_clock_skew_ms < 0 or self.watchdog_timeout_s <= 0:
            raise ValueError("clock skew must be nonnegative and watchdog positive")
        if (
            self.minimum_clearance_m <= 0
            or self.max_sensor_range_m <= self.minimum_clearance_m
            or self.assumed_deceleration_mps2 <= 0
            or self.max_actuation_delay_s < 0
        ):
            raise ValueError("safety envelope parameters must be valid positive values")
        if self.control_token and len(self.control_token) < 16:
            raise ValueError(
                "control token must be at least 16 characters when configured"
            )
        if not math.isfinite(self.control_request_max_age_s) or not (
            0 < self.control_request_max_age_s <= 300
        ):
            raise ValueError("control request max age must be in (0, 300] seconds")

    @classmethod
    def from_env(cls) -> "Settings":
        transport = os.getenv("SENTINELX_TRANSPORT", "mock").strip().lower()
        if transport not in {"mock", "qnx"}:
            raise ValueError("SENTINELX_TRANSPORT must be 'mock' or 'qnx'")
        return cls(
            transport=transport,
            qnx_host=os.getenv("SENTINELX_QNX_HOST", "127.0.0.1"),
            qnx_port=int(os.getenv("SENTINELX_QNX_PORT", "8765")),
            qnx_estop_port=int(os.getenv("SENTINELX_QNX_ESTOP_PORT", "8766")),
            gateway_timeout_s=float(os.getenv("SENTINELX_GATEWAY_TIMEOUT_S", "0.25")),
            gateway_heartbeat_interval_s=float(
                os.getenv("SENTINELX_GATEWAY_HEARTBEAT_INTERVAL_S", "1.0")
            ),
            agent_timeout_s=float(os.getenv("SENTINELX_AGENT_TIMEOUT_S", "0.2")),
            max_frame_bytes=int(os.getenv("SENTINELX_MAX_FRAME_BYTES", "1024")),
            max_linear_mps=float(os.getenv("SENTINELX_MAX_LINEAR_MPS", "1.0")),
            max_angular_rps=float(os.getenv("SENTINELX_MAX_ANGULAR_RPS", "1.5")),
            max_command_age_ms=int(os.getenv("SENTINELX_MAX_COMMAND_AGE_MS", "500")),
            max_clock_skew_ms=int(os.getenv("SENTINELX_MAX_CLOCK_SKEW_MS", "1000")),
            max_sensor_age_ms=int(os.getenv("SENTINELX_MAX_SENSOR_AGE_MS", "250")),
            max_sensor_range_m=float(os.getenv("SENTINELX_MAX_SENSOR_RANGE_M", "50.0")),
            minimum_clearance_m=float(
                os.getenv("SENTINELX_MINIMUM_CLEARANCE_M", "0.25")
            ),
            assumed_deceleration_mps2=float(
                os.getenv("SENTINELX_ASSUMED_DECELERATION_MPS2", "0.8")
            ),
            max_actuation_delay_s=float(
                os.getenv("SENTINELX_MAX_ACTUATION_DELAY_S", "0.2")
            ),
            watchdog_timeout_s=float(os.getenv("SENTINELX_WATCHDOG_TIMEOUT_S", "2.0")),
            log_level=os.getenv("SENTINELX_LOG_LEVEL", "INFO").upper(),
            log_format=os.getenv("SENTINELX_LOG_FORMAT", "text").lower(),
            control_token=os.getenv("SENTINELX_CONTROL_TOKEN", "").strip(),
            control_request_max_age_s=float(
                os.getenv("SENTINELX_CONTROL_REQUEST_MAX_AGE_S", "30.0")
            ),
        )
