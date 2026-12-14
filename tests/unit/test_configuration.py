import json
import logging
from pathlib import Path

from backend.app.config import Settings
from backend.app.logging_config import JsonLogFormatter
from backend.app.schemas.commands import ProposalCommand


def test_settings_load_environment_configuration(monkeypatch) -> None:
    monkeypatch.setenv("SENTINELX_TRANSPORT", "mock")
    monkeypatch.setenv("SENTINELX_MAX_LINEAR_MPS", "0.7")
    monkeypatch.setenv("SENTINELX_AGENT_TIMEOUT_S", "0.4")
    monkeypatch.setenv("SENTINELX_WATCHDOG_TIMEOUT_S", "1.25")
    monkeypatch.setenv("SENTINELX_LOG_LEVEL", "debug")
    monkeypatch.setenv("SENTINELX_LOG_FORMAT", "json")

    settings = Settings.from_env()

    assert settings.max_linear_mps == 0.7
    assert settings.agent_timeout_s == 0.4
    assert settings.watchdog_timeout_s == 1.25
    assert settings.log_level == "DEBUG"
    assert settings.log_format == "json"


def test_protocol_schema_matches_proposal_model_fields() -> None:
    schema_path = Path(__file__).parents[2] / "protocol" / "sentinelx-v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    proposal_schema = schema["$defs"]["proposal"]

    assert set(proposal_schema["required"]) == set(ProposalCommand.model_fields)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_agent_protocol_schema_requires_complete_versioned_proposals() -> None:
    from ai.protocol import AgentCommand

    schema_path = (
        Path(__file__).parents[2] / "protocol" / "agent-command-v1.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert set(schema["required"]) == set(AgentCommand.model_fields)
    assert schema["properties"]["movement_proposal"]["$ref"] == (
        "#/$defs/movement_proposal"
    )
    assert schema["properties"]["hazard_information"]["$ref"] == (
        "#/$defs/hazard_information"
    )


def test_json_logging_formatter_emits_structured_fields() -> None:
    record = logging.LogRecord(
        name="sentinelx.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="configuration loaded",
        args=(),
        exc_info=None,
    )

    formatted = json.loads(JsonLogFormatter().format(record))

    assert formatted["level"] == "INFO"
    assert formatted["logger"] == "sentinelx.test"
    assert formatted["message"] == "configuration loaded"
