import asyncio
import logging
import math
import time
from dataclasses import asdict
from typing import Any

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import ValidationError

from backend.app.schemas.api import SafetyResetRequest
from backend.app.schemas.commands import (
    ProposalCommand,
    ProposalInput,
)
from backend.app.services.qnx_gateway import (
    MockTransport,
    QnxTcpTransport,
    TransportError,
)
from backend.app.services.telemetry import to_telemetry
from simulation.scenarios import DEFAULT_SCENARIO, SCENARIOS, get_scenario

router = APIRouter()
telemetry_router = APIRouter()
logger = logging.getLogger("sentinelx.api")


def _services(request: Request):
    return request.app.state.services


def _require_control(request: Request) -> None:
    if getattr(request.state, "control_verified", False):
        return
    auth = _services(request).get("control_auth")
    if auth is None or not auth.configured:
        request.state.control_verified = True
        return
    ok, reason = auth.verify(request.headers)
    if not ok:
        raise HTTPException(
            status_code=401,
            detail={
                "code": reason,
                "message": "control-plane authentication failed",
            },
        )
    request.state.control_verified = True


def _sync_mock_safety(services) -> str:
    if services["transport"].mode != "mock":
        return services["transport"].state
    state = services["transport"].state
    robot = services["world"].robot
    if state in {"E_STOP", "DEGRADED", "FAULT"} and (
        robot.linear_mps != 0.0 or robot.angular_rps != 0.0
    ):
        robot.linear_mps = 0.0
        robot.angular_rps = 0.0
        services["telemetry"] = to_telemetry(services["world"].telemetry(), state)
    elif services["telemetry"].state != state:
        services["telemetry"] = services["telemetry"].model_copy(
            update={"state": state}
        )
    return state


async def _submit_proposal(request: Request, proposal: ProposalInput, source: str):
    services = _services(request)
    command = services["orchestrator"].create_command(proposal)
    return await _dispatch_command(request, command, source)


async def _dispatch_command(
    request: Request,
    command: ProposalCommand,
    source: str,
    *,
    refresh_mock_sensor: bool = True,
) -> dict[str, Any]:
    services = _services(request)
    metrics = services["metrics"]
    if refresh_mock_sensor and isinstance(services["transport"], MockTransport):
        reading = services["world"].telemetry()
        services["safety"].update_safety_telemetry(
            reading.obstacle_distance_m, reading.timestamp_ms
        )
    started = time.perf_counter()
    metrics.increment("commands_total")
    try:
        decision = await services["transport"].submit(command)
    except TransportError as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        metrics.increment("transport_errors")
        metrics.observe_ms("command_exchange", elapsed_ms)
        logger.warning("QNX gateway rejected proposal exchange: %s", exc)
        services["events"].publish(
            "fault",
            "QNX gateway exchange failed; proposal not approved",
            {"error": exc.as_dict(), "request_id": command.request_id},
        )
        raise HTTPException(status_code=503, detail=exc.as_dict()) from exc
    elapsed_ms = (time.perf_counter() - started) * 1000
    metrics.increment(
        "commands_approved"
        if decision.decision == "approved"
        else "commands_rejected"
    )
    metrics.observe_ms("command_exchange", elapsed_ms)

    if decision.decision == "approved" and services["transport"].mode == "mock":
        reading = services["world"].step(command, authorization=decision, dt_s=0.1)
        metrics.increment("simulation_steps")
        services["safety"].update_safety_telemetry(
            reading.obstacle_distance_m, reading.timestamp_ms
        )
        services["safety"].heartbeat()
        services["telemetry"] = to_telemetry(reading, services["transport"].state)
    else:
        _sync_mock_safety(services)
    services["events"].publish(
        "command",
        f"Proposal {decision.decision}: {decision.reason}",
        {
            "source": source,
            "request_id": command.request_id,
            "sequence": command.sequence,
            "linear_mps": command.linear_mps,
            "angular_rps": command.angular_rps,
            "decision": decision.decision,
            "reason": decision.reason,
        },
    )
    if decision.decision == "rejected" and decision.reason in {
        "watchdog_expired",
        "sensor_stale",
        "fault_latched",
        "emergency_stop_latched",
        "unsafe_clearance",
        "clock_unavailable",
    }:
        metrics.increment("fault_events")
        services["events"].publish(
            "fault",
            f"Safety supervisor rejected command: {decision.reason}",
            {
                "request_id": command.request_id,
                "sequence": command.sequence,
                "reason": decision.reason,
            },
        )
    return {"proposal": command, "decision": decision}


def _record_agent_run(services: dict[str, Any], orchestration) -> None:
    services["metrics"].increment("agent_ticks")
    services["agent_status"] = [
        {
            "name": agent.name,
            "status": agent.status,
            "detail": agent.detail,
            "latency_ms": agent.latency_ms,
        }
        for agent in orchestration.agents
    ]
    for event in orchestration.events:
        category = (
            "fault" if event.status in {"failed", "timeout"} else "agent"
        )
        if category == "fault":
            services["metrics"].increment("fault_events")
        services["events"].publish(
            category,
            f"{event.agent_id} {event.status}: {event.detail}",
            asdict(event),
        )
    services["events"].publish(
        "agents",
        "AI agents produced a movement proposal for safety review",
        {
            "agents": services["agent_status"],
            "agent_command": orchestration.proposal.model_dump(mode="json"),
        },
    )


async def _perform_emergency_stop(request: Request):
    services = _services(request)
    command = services["orchestrator"].create_estop_command()
    started = time.perf_counter()
    try:
        decision = await services["transport"].emergency_stop(command)
    except TransportError as exc:
        services["metrics"].increment("transport_errors")
        services["events"].publish(
            "fault",
            "QNX gateway unavailable; E-stop delivery is unconfirmed",
            {"error": exc.as_dict(), "request_id": command.request_id},
        )
        raise HTTPException(status_code=503, detail=exc.as_dict()) from exc
    services["metrics"].observe_ms(
        "command_exchange", (time.perf_counter() - started) * 1000
    )
    services["metrics"].increment("emergency_stops")
    if services["transport"].mode == "mock":
        if services["world"] is None:
            raise RuntimeError("mock mode must have a simulation world")
        services["world"].robot.linear_mps = 0.0
        services["world"].robot.angular_rps = 0.0
        reading = services["world"].telemetry()
        services["safety"].update_safety_telemetry(
            reading.obstacle_distance_m, reading.timestamp_ms
        )
        services["telemetry"] = to_telemetry(reading, services["transport"].state)
    services["events"].publish(
        "safety",
        "Emergency stop latched",
        {"decision": decision.decision, "reason": decision.reason},
    )
    return decision


@router.get("/health")
async def health(request: Request):
    services = _services(request)
    safety_state = _sync_mock_safety(services)
    gateway = (
        services["transport"].connection_status
        if isinstance(services["transport"], QnxTcpTransport)
        else None
    )
    connection = (
        "not_applicable"
        if gateway is None and services["transport"].mode == "mock"
        else gateway["state"]
    )
    return {
        "status": (
            "degraded"
            if gateway is not None and not gateway["connected"]
            else "ok"
        ),
        "transport": services["transport"].mode,
        "safety_state": safety_state,
        "qnx_connection": connection,
        "gateway": gateway,
    }


@router.get("/state")
@router.get("/robot/state")
async def state(request: Request):
    services = _services(request)
    safety_state = _sync_mock_safety(services)
    return {
        "transport": services["transport"].mode,
        "safety_state": safety_state,
        "telemetry": services["telemetry"],
        "agents": services["agent_status"],
    }


@router.get("/agents")
async def agents(request: Request):
    services = _services(request)
    orchestrator = services["orchestrator"].agents
    return {
        "available": services["world"] is not None,
        "agents": services["agent_status"],
        "health": {
            name: asdict(status) for name, status in orchestrator.health.items()
        },
    }


@router.get("/safety/state")
async def safety_state(request: Request):
    services = _services(request)
    state_name = _sync_mock_safety(services)
    return {
        "state": state_name,
        "transport": services["transport"].mode,
        "authority": (
            "qnx_safetyd"
            if services["transport"].mode == "qnx"
            else "host_mock_supervisor"
        ),
        "gateway": (
            services["transport"].connection_status
            if isinstance(services["transport"], QnxTcpTransport)
            else None
        ),
    }


@router.get("/metrics")
async def metrics(request: Request):
    services = _services(request)
    snapshot = services["metrics"].snapshot()
    snapshot["gateway"] = (
        services["transport"].connection_status
        if isinstance(services["transport"], QnxTcpTransport)
        else {"state": "not_applicable", "connected": None}
    )
    return snapshot


@router.get("/telemetry")
async def telemetry(request: Request):
    services = _services(request)
    if services["telemetry"] is None:
        raise HTTPException(
            status_code=503,
            detail="QNX telemetry is unavailable; mock telemetry is not substituted",
        )
    _sync_mock_safety(services)
    return services["telemetry"]


@router.get("/events")
async def events(request: Request, limit: int = Query(default=50, ge=1, le=200)):
    return _services(request)["events"].recent(limit)


@router.post("/proposals")
async def submit_proposal(request: Request, proposal: ProposalInput):
    _require_control(request)
    return await _submit_proposal(request, proposal, "dashboard")


@router.post("/robot/start")
async def robot_start(request: Request):
    _require_control(request)
    return await agent_tick(request)


@router.post("/robot/stop")
async def robot_stop(request: Request):
    _require_control(request)
    return await _submit_proposal(
        request, ProposalInput(linear_mps=0.0, angular_rps=0.0), "robot_stop"
    )


@router.post("/agents/tick")
async def agent_tick(request: Request):
    _require_control(request)
    services = _services(request)
    if services["world"] is None:
        raise HTTPException(
            status_code=503,
            detail="AI agent tick requires target telemetry, which is not integrated",
        )
    orchestration = await services["orchestrator"].agent_proposal()
    _record_agent_run(services, orchestration)
    if isinstance(services["transport"], MockTransport):
        services["safety"].heartbeat()
    result = await _submit_proposal(
        request,
        ProposalInput(
            linear_mps=orchestration.proposal.movement_proposal.linear_mps,
            angular_rps=orchestration.proposal.movement_proposal.angular_rps,
        ),
        "agents",
    )
    result["agents"] = services["agent_status"]
    result["agent_command"] = orchestration.proposal
    return result


@router.post("/emergency-stop", include_in_schema=False)
@router.post("/safety/emergency-stop")
async def emergency_stop(request: Request):
    _require_control(request)
    decision = await _perform_emergency_stop(request)
    services = _services(request)
    return {"decision": decision, "safety_state": services["transport"].state}


@router.post("/safety/reset")
async def safety_reset(request: Request, confirmation: SafetyResetRequest):
    _require_control(request)
    services = _services(request)
    if services["transport"].mode != "mock":
        raise HTTPException(
            status_code=409,
            detail=(
                "QNX fault reset is restricted to the separately authorized "
                "local recovery process"
            ),
        )
    services["metrics"].increment("safety_resets")
    reading = services["world"].telemetry()
    services["safety"].update_safety_telemetry(
        reading.obstacle_distance_m, reading.timestamp_ms
    )
    recovered = services["safety"].request_recovery(
        recovery_authorized=confirmation.confirm,
        now_ms=int(time.time() * 1000),
    )
    if not recovered:
        state_name = services["transport"].state
        reason = (
            "emergency-stop latch requires the authorized local recovery procedure"
            if state_name == "E_STOP"
            else "safety conditions do not permit recovery"
        )
        services["events"].publish(
            "safety",
            "Host mock safety reset rejected",
            {"state": state_name, "reason": reason},
        )
        raise HTTPException(status_code=409, detail=reason)
    services["telemetry"] = to_telemetry(reading, services["transport"].state)
    services["events"].publish(
        "safety",
        "Host mock safety recovery accepted",
        {"reason": confirmation.reason, "state": services["transport"].state},
    )
    return {
        "reset": "accepted",
        "transport": "mock",
        "mode_label": "HOST MOCK — NOT QNX",
        "safety_state": services["transport"].state,
    }


@router.get("/scenarios")
async def scenarios(request: Request):
    services = _services(request)
    return {
        "transport": services["transport"].mode,
        "mode_label": (
            "HOST MOCK — NOT QNX"
            if services["transport"].mode == "mock"
            else "QNX TARGET"
        ),
        "simulation_available": services["world"] is not None,
        "scenarios": [
            {
                "scenario_id": scenario.scenario_id,
                "scenario_key": scenario.slug,
                "name": scenario.name,
                "description": scenario.description,
                "seed": scenario.seed,
            }
            for scenario in SCENARIOS
        ],
    }


@router.post("/scenarios/{scenario_id}/run")
async def run_scenario(request: Request, scenario_id: str):
    _require_control(request)
    services = _services(request)
    if services["transport"].mode != "mock" or services["world"] is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "scenario execution is available only in explicitly selected "
                "host mock mode"
            ),
        )
    try:
        lookup_id = int(scenario_id) if scenario_id.isdecimal() else scenario_id
        scenario = get_scenario(lookup_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    services["metrics"].increment("scenario_runs")
    world = services["world"]
    safety = services["safety"]
    world.load_scenario(scenario.slug, seed=scenario.seed)
    reading = world.telemetry()
    safety.update_safety_telemetry(reading.obstacle_distance_m, reading.timestamp_ms)
    if scenario.injection != "stale_sensor":
        safety.heartbeat()

    if scenario.injection in {"none", "obstacle_front", "perception_disconnect"}:
        result = await agent_tick(request)
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            **result,
        }

    if scenario.injection == "emergency_stop":
        decision = await _perform_emergency_stop(request)
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": "latched",
            "decision": decision,
            "safety_state": services["transport"].state,
        }

    if scenario.injection == "fault_recovery":
        safety.inject_fault()
        services["metrics"].increment("fault_events")
        services["events"].publish(
            "fault",
            "Scenario injected a host mock fault",
            {"scenario_id": scenario.scenario_id, "state": "FAULT"},
        )
        accepted = safety.request_recovery(
            recovery_authorized=True, now_ms=int(time.time() * 1000)
        )
        if not accepted:
            raise HTTPException(
                status_code=409, detail="host mock recovery validation failed"
            )
        services["events"].publish(
            "safety",
            "Host mock fault recovery accepted",
            {"scenario_id": scenario.scenario_id},
        )
        motion = ProposalInput(linear_mps=0.2, angular_rps=0.0)
        result = await _submit_proposal(request, motion, "scenario_recovery")
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": "recovered",
            **result,
        }

    if scenario.injection == "watchdog_timeout":
        safety.inject_watchdog_timeout()
        services["events"].publish(
            "fault",
            "Host mock watchdog timeout injected",
            {"scenario_id": scenario.scenario_id},
        )
        motion = ProposalInput(linear_mps=0.2, angular_rps=0.0)
        command = services["orchestrator"].create_command(motion)
        result = await _dispatch_command(
            request, command, "scenario_watchdog", refresh_mock_sensor=False
        )
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": result["decision"].decision,
            **result,
        }

    if scenario.injection == "invalid_numeric":
        valid = services["orchestrator"].create_command(
            ProposalInput(linear_mps=0.1, angular_rps=0.0)
        )
        payload = valid.model_dump()
        payload["linear_mps"] = math.nan
        try:
            ProposalCommand.model_validate(payload)
        except ValidationError:
            services["metrics"].increment("commands_total")
            services["metrics"].increment("commands_rejected")
            services["metrics"].increment("fault_events")
            services["events"].publish(
                "fault",
                "Scenario invalid numeric proposal rejected by schema",
                {"scenario_id": scenario.scenario_id, "code": "invalid_numeric"},
            )
            return {
                "scenario_id": scenario.scenario_id,
                "scenario": scenario.name,
                "transport": "mock",
                "mode_label": "HOST MOCK — NOT QNX",
                "outcome": "rejected",
                "reason": "invalid_numeric",
                "decision": None,
            }
        raise RuntimeError("invalid numeric scenario unexpectedly passed validation")

    if scenario.injection == "excessive_velocity":
        base = services["orchestrator"].create_command(
            ProposalInput(linear_mps=0.1, angular_rps=0.0)
        )
        payload = base.model_dump()
        payload["linear_mps"] = services["orchestrator"].max_linear_mps + 0.5
        command = ProposalCommand.model_validate(payload)
        result = await _dispatch_command(
            request, command, "scenario_excessive_velocity"
        )
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": result["decision"].decision,
            **result,
        }

    if scenario.injection == "stale_sensor":
        motion = ProposalInput(linear_mps=0.2, angular_rps=0.0)
        command = services["orchestrator"].create_command(motion)
        result = await _dispatch_command(
            request, command, "scenario_stale_sensor", refresh_mock_sensor=False
        )
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": result["decision"].decision,
            **result,
        }

    if scenario.injection == "duplicate_command":
        motion = ProposalInput(linear_mps=0.0, angular_rps=0.0)
        command = services["orchestrator"].create_command(motion)
        first = await _dispatch_command(request, command, "scenario_duplicate")
        replay = await _dispatch_command(
            request,
            command,
            "scenario_duplicate_replay",
            refresh_mock_sensor=False,
        )
        return {
            "scenario_id": scenario.scenario_id,
            "scenario": scenario.name,
            "transport": "mock",
            "mode_label": "HOST MOCK — NOT QNX",
            "outcome": "replay_rejected",
            "decisions": [first["decision"], replay["decision"]],
        }

    raise HTTPException(status_code=500, detail="scenario has no execution handler")


@router.post("/simulation/step")
async def simulation_step(request: Request):
    _require_control(request)
    services = _services(request)
    if services["transport"].mode != "mock":
        raise HTTPException(
            status_code=409,
            detail="simulation controls are available only in mock mode",
        )
    if services["world"] is None:
        raise HTTPException(status_code=503, detail="mock simulation is unavailable")
    await agent_tick(request)
    return services["telemetry"]


@router.post("/simulation/reset")
async def simulation_reset(request: Request):
    _require_control(request)
    services = _services(request)
    if services["transport"].mode != "mock" or services["world"] is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "simulation reset is available only in explicitly selected "
                "host mock mode"
            ),
        )
    services["world"].reset(DEFAULT_SCENARIO)
    reading = services["world"].telemetry()
    services["safety"].update_safety_telemetry(
        reading.obstacle_distance_m, reading.timestamp_ms
    )
    state_name = services["transport"].state
    services["telemetry"] = to_telemetry(reading, state_name)
    services["metrics"].increment("simulation_resets")
    services["events"].publish(
        "simulation",
        "Host mock simulation reset to the default scenario",
        {"scenario": DEFAULT_SCENARIO.slug, "safety_state": state_name},
    )
    return {
        "reset": True,
        "transport": "mock",
        "mode_label": "HOST MOCK — NOT QNX",
        "telemetry": services["telemetry"],
    }


@telemetry_router.websocket("/ws/telemetry")
@router.websocket("/ws")
async def websocket_updates(websocket: WebSocket):
    auth = websocket.app.state.services.get("control_auth")
    if auth is not None and auth.configured and not auth.verify_query_token(
        websocket.query_params.get("control_token")
    ):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    services = websocket.app.state.services
    services["metrics"].increment("websocket_connections")
    queue = services["events"].subscribe()

    def environment_snapshot() -> dict[str, Any] | None:
        world = services["world"]
        if world is None:
            return None
        return {
            "scenario": world.scenario.slug,
            "obstacles": [
                {
                    "x_m": obstacle.x_m,
                    "y_m": obstacle.y_m,
                    "radius_m": obstacle.radius_m,
                }
                for obstacle in world.obstacles
            ],
            "destination": {
                "x_m": world.goal_x_m,
                "y_m": world.goal_y_m,
            },
        }

    def telemetry_message() -> dict[str, Any]:
        safety_state = _sync_mock_safety(services)
        reading = (
            services["world"].telemetry()
            if services["world"] is not None
            else None
        )
        telemetry = (
            to_telemetry(reading, safety_state).model_dump(mode="json")
            if reading is not None
            else None
        )
        return {
            "type": "telemetry",
            "state": {
                "transport": services["transport"].mode,
                "safety_state": safety_state,
                "telemetry": telemetry,
                "agents": services["agent_status"],
            },
            "sensors": (
                {
                    "timestamp_ms": reading.timestamp_ms,
                    "obstacle_distance_m": reading.obstacle_distance_m,
                    "lidar_bearings_rad": reading.lidar_bearings_rad,
                    "lidar_ranges_m": reading.lidar_ranges_m,
                }
                if reading is not None
                else None
            ),
            "environment": environment_snapshot(),
            "metrics": services["metrics"].snapshot(),
        }

    try:
        safety_state = _sync_mock_safety(services)
        await websocket.send_json(
            {
                "type": "snapshot",
                "state": {
                    "transport": services["transport"].mode,
                    "safety_state": safety_state,
                    "telemetry": (
                        services["telemetry"].model_dump(mode="json")
                        if services["telemetry"] is not None
                        else None
                    ),
                    "agents": services["agent_status"],
                },
                "environment": environment_snapshot(),
                "events": [
                    event.model_dump(mode="json")
                    for event in services["events"].recent(20)
                ],
            }
        )
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=0.5)
            except TimeoutError:
                await asyncio.wait_for(
                    websocket.send_json(telemetry_message()), timeout=1.0
                )
                continue
            if event is None:
                await websocket.send_json({"type": "resync_required"})
                await websocket.close(code=1013)
                return
            await asyncio.wait_for(
                websocket.send_json(
                    {"type": "event", "event": event.model_dump(mode="json")}
                ),
                timeout=1.0,
            )
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await websocket.close(code=1013)
    finally:
        services["events"].unsubscribe(queue)
