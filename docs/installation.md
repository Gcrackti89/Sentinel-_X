# Installation

## Host development

Prerequisites: Python 3.11+ and Node.js 20+. On Windows PowerShell:

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
$env:SENTINELX_TRANSPORT = "mock"
python -m uvicorn backend.app.main:app --reload
```

On Linux, run `sh scripts/setup.sh`, then activate `.venv/bin/activate`.

`.env.example` lists supported variables for reference; the service reads
process environment variables and does not automatically load `.env` files.
`SENTINELX_AGENT_TIMEOUT_S` bounds the host-side execution wait for each
deterministic agent; a timeout is recorded and causes a zero-motion recovery
proposal, which still requires independent safety-supervisor review.
The root `requirements.txt` includes runtime dependencies from
`backend/requirements.txt` and host test/lint dependencies. To install only the
backend runtime packages, run `python -m pip install -r backend/requirements.txt`.
The runtime requirements include NumPy for the host simulation and LiDAR model.

In another terminal:

```powershell
cd dashboard
npm ci
npm run dev
```

For reproducible Python installs use the pinned lockfile:
`python -m pip install -r requirements.lock` (regenerate it after changing
`requirements.txt`; see `docs/MAINTAINERS_GUIDE.md`). Dashboard build-time
variables (in `dashboard/.env.local`, git-ignored): `VITE_API_BASE_URL`
(default `http://127.0.0.1:8000/api`) and, when control-token auth is
enabled on the backend, `VITE_SENTINELX_CONTROL_TOKEN` with the same value
as `SENTINELX_CONTROL_TOKEN`. See `SECRETS_AND_CONFIGURATION.md`.

Open the Vite URL (normally `http://127.0.0.1:5173`). The API is available at
`http://127.0.0.1:8000/docs`. Mock mode runs only the host development double
and virtual robot.

## QNX target integration

QNX SDP 8.0, license/host setup, an x86_64 QNX target variant, QEMU-compatible
image/BSP, and any robot-specific driver are external prerequisites. Confirm the
supported target variant, C++ mode, and networking link flags in the installed
SDK documentation. The Makefile intentionally does not choose a variant.

Build the QNX processes in an SDP shell:

```sh
make -C qnx qnx QNX_VARIANT=toolchain_reported_variant \
  QNX_VARIANT_OPTION=documented_variant_option_prefix \
  QNX_CXXFLAGS='documented_supported_C++_flags' \
  QNX_GATEWAY_LDFLAGS='documented_socket_link_flags'
```

This builds the supervisor, gateway, and standalone simulator only when the
QNX compiler, headers, libraries, and documented variant are available. The
gateway must have permission to bind its configured ports and run the E-stop
listener at a higher real-time priority. The host must be configured with
`SENTINELX_TRANSPORT=qnx`, `SENTINELX_QNX_HOST`, and both ports. QNX mode does
not use the host mock if target connection fails.

The repository does not include a QNX image, QEMU machine profile, device
driver, authenticated network setup, or physical E-stop integration; these
must be supplied and validated for the target system.

In QNX mode, `/api/state` reports telemetry as unavailable (`null`) until an
actual target telemetry service is integrated. `/api/telemetry` and AI agent
ticks return an explicit service error instead of presenting host simulation
data.

Before starting `sentinel-safetyd`, set `SENTINELX_HEALTH_PID` and
`SENTINELX_RECOVERY_PID` to distinct trusted local process IDs. Sensor
timestamps must come from the target monotonic clock. The supervisor rejects
health messages or recovery requests from other PIDs; the health producer,
recovery service, and secure process/PID provisioning are deployment-specific
and are not included. `sentinel-simulator` runs its own in-process supervisor
and is not a substitute for these QNX services.
