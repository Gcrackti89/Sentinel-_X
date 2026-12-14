import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai.orchestrator import AgentOrchestrator
from backend.app.api.routes import router, telemetry_router
from backend.app.auth import ControlAuth
from backend.app.config import Settings
from backend.app.logging_config import configure_logging
from backend.app.services.event_service import EventService
from backend.app.services.metrics import MetricsService
from backend.app.services.mock_supervisor import MockSafetySupervisor
from backend.app.services.orchestrator import OrchestrationService
from backend.app.services.qnx_gateway import MockTransport, QnxTcpTransport
from backend.app.services.telemetry import to_telemetry
from simulation.world import SimulationWorld


async def _validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    detail = [
        {
            "loc": error.get("loc", []),
            "msg": error.get("msg", ""),
            "type": error.get("type", ""),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings.from_env()
    configure_logging(config)
    world = SimulationWorld() if config.transport == "mock" else None
    agents = AgentOrchestrator(
        agent_timeout_s=config.agent_timeout_s,
        max_sensor_age_ms=config.max_sensor_age_ms,
        max_sensor_range_m=config.max_sensor_range_m,
    )
    orchestration = OrchestrationService(config, world, agents)
    events = EventService()
    if config.transport == "mock":
        supervisor = MockSafetySupervisor(config)
        transport = MockTransport(supervisor)
    elif config.transport == "qnx":
        supervisor = None
        transport = QnxTcpTransport(config)
    else:
        raise ValueError(f"unsupported transport mode: {config.transport}")

    initial_reading = world.telemetry() if world is not None else None
    if supervisor is not None and initial_reading is not None:
        supervisor.update_safety_telemetry(
            initial_reading.obstacle_distance_m, initial_reading.timestamp_ms
        )
    services = {
        "transport": transport,
        "safety": supervisor,
        "world": world,
        "orchestrator": orchestration,
        "events": events,
        "metrics": MetricsService(),
        "control_auth": ControlAuth(
            config.control_token, config.control_request_max_age_s
        ),
        "telemetry": (
            to_telemetry(initial_reading, transport.state)
            if initial_reading is not None
            else None
        ),
        "agent_status": [],
    }
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        transport = app.state.services["transport"]
        if isinstance(transport, QnxTcpTransport):
            await transport.start()
        try:
            yield
        finally:
            if isinstance(transport, QnxTcpTransport):
                await transport.close()

    app = FastAPI(title="SentinelX", version="0.2.0", lifespan=lifespan)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.state.services = services
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=[
            "Content-Type",
            "X-SentinelX-Control-Token",
            "X-SentinelX-Timestamp-Ms",
            "X-SentinelX-Nonce",
        ],
    )
    app.include_router(router, prefix="/api")
    app.include_router(telemetry_router)
    if not config.control_token:
        logging.getLogger("sentinelx").warning(
            "control-plane authentication is not configured "
            "(SENTINELX_CONTROL_TOKEN unset); bind to loopback only"
        )
    return app


app = create_app()
