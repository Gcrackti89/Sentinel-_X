# SentinelX Demo Video Script

**Length:** about 2 minutes  
**Mode:** host mock and deterministic simulation only  
**Disclosure:** show the `HOST MOCK · NOT QNX` badge; do not imply a QNX boot,
native IPC run, physical robot, or certified safety function.

## Setup

In PowerShell terminal 1:

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
$env:SENTINELX_TRANSPORT = "mock"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In PowerShell terminal 2:

```powershell
Set-Location dashboard
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Do not connect this demo to physical actuators.

## Storyboard and narration

| Time | Picture / action | Narration |
| --- | --- | --- |
| 0:00–0:12 | Title card and dashboard status badge | “SentinelX separates AI movement proposals from safety authorization. This demonstration uses a host mock, not QNX.” |
| 0:12–0:32 | Dashboard map, sensor charts, agents, safety panel | “Four deterministic agents analyze the simulated sensor stream. Their outputs are proposals; the supervisor decides whether they pass.” |
| 0:32–0:52 | Select scenario 03, excessive velocity; click **Run**; show rejection/event | “The excessive-velocity scenario is rejected by the independent host mock’s configured limit. The map does not advance on that rejected command.” |
| 0:52–1:10 | Navigate to Agents and Telemetry | “Agent health, backend telemetry, and events are delivered to the dashboard through the API and WebSocket.” |
| 1:10–1:28 | Open Safety Center; activate emergency stop | “The development E-stop latches the host supervisor and inhibits normal movement. This is not a physical E-stop.” |
| 1:28–1:42 | Show latch remains after simulation reset | “Resetting the simulated pose does not clear the safety latch.” |
| 1:42–2:00 | Closing card with unverified components | “The portable C++ core has host tests. QNX SDP 8.0, QEMU, target IPC, sensor/recovery processes, and actuator integration remain unverified or incomplete.” |

Record only actual UI output. Do not overlay fabricated QNX terminal output,
latency, CPU, memory, or robot telemetry. Host benchmark results and their
limits are in [`testing.md`](testing.md).
