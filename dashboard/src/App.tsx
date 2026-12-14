import { useCallback, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  Activity,
  Bot,
  Cpu,
  Gauge,
  ShieldAlert,
  TerminalSquare,
} from "lucide-react";
import AgentPanel from "./components/AgentPanel";
import CommandControls from "./components/CommandControls";
import EventLog from "./components/EventLog";
import PerformancePanel from "./components/PerformancePanel";
import RobotMap from "./components/RobotMap";
import SafetyPanel from "./components/SafetyPanel";
import Sidebar, { DashboardPage } from "./components/Sidebar";
import TelemetryCharts, { TelemetryPoint } from "./components/TelemetryCharts";
import TelemetryPanel from "./components/TelemetryPanel";
import { useWebSocket } from "./hooks/useWebSocket";
import {
  AgentStatus,
  api,
  MetricsSnapshot,
  Scenario,
  SentinelEvent,
  SentinelState,
} from "./services/api";

type ApiHealth = {
  status: string;
  transport: "mock" | "qnx";
  safety_state: string;
  qnx_connection: string;
};

const pageMeta: Record<DashboardPage, { eyebrow: string; title: string }> = {
  dashboard: { eyebrow: "OPERATIONS / OVERVIEW", title: "Mission dashboard" },
  agents: { eyebrow: "AUTONOMY / PROPOSAL PIPELINE", title: "Agent operations" },
  safety: { eyebrow: "INDEPENDENT AUTHORITY / QNX", title: "Safety center" },
  telemetry: { eyebrow: "SENSORS / PERFORMANCE", title: "Telemetry" },
  events: { eyebrow: "SYSTEM AUDIT / LIVE", title: "Event stream" },
};

function CounterCard({
  icon,
  label,
  value,
  detail,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <article className="stat-card">
      <div className="stat-icon">{icon}</div>
      <div className="stat-copy">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  );
}

function unavailable(reason: string) {
  return (
    <section className="panel unavailable-panel">
      <div className="unavailable-icon"><Activity size={18} /></div>
      <p className="eyebrow">DATA SOURCE UNAVAILABLE</p>
      <h2>Live telemetry not available</h2>
      <p>{reason}</p>
    </section>
  );
}

export default function App() {
  const [page, setPage] = useState<DashboardPage>("dashboard");
  const [state, setState] = useState<SentinelState | null>(null);
  const [health, setHealth] = useState<ApiHealth | null>(null);
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [eventsFromApi, setEventsFromApi] = useState<SentinelEvent[]>([]);
  const [selectedScenario, setSelectedScenario] = useState("");
  const [paused, setPaused] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lastDecision, setLastDecision] = useState("");
  const [history, setHistory] = useState<TelemetryPoint[]>([]);
  const [clock, setClock] = useState(() => new Date());
  const {
    connected,
    snapshot,
    events: liveEvents,
    sensors,
    environment,
    lastMessageAt,
  } = useWebSocket();

  const refresh = useCallback(async () => {
    try {
      const [nextState, nextHealth, nextMetrics, scenarioData, nextEvents] =
        await Promise.all([
          api.state(),
          api.health(),
          api.metrics(),
          api.scenarios(),
          api.events(),
        ]);
      setState(nextState);
      setHealth(nextHealth);
      setMetrics(nextMetrics);
      setScenarios(scenarioData.scenarios);
      setEventsFromApi(nextEvents);
      setSelectedScenario((current) =>
        current || String(scenarioData.scenarios[0]?.scenario_id ?? ""),
      );
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Backend unavailable");
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    const clockTimer = window.setInterval(() => setClock(new Date()), 1000);
    return () => {
      window.clearInterval(timer);
      window.clearInterval(clockTimer);
    };
  }, [refresh]);

  useEffect(() => {
    if (snapshot) setState(snapshot);
  }, [snapshot]);

  useEffect(() => {
    const telemetry = state?.telemetry;
    if (!telemetry) return;
    setHistory((current) => {
      const point: TelemetryPoint = {
        timestamp_ms: telemetry.timestamp_ms,
        linear_mps: telemetry.linear_mps,
        angular_rps: telemetry.angular_rps,
        obstacle_distance_m:
          sensors?.obstacle_distance_m ?? telemetry.obstacle_distance_m,
      };
      if (current[current.length - 1]?.timestamp_ms === point.timestamp_ms) {
        return [...current.slice(0, -1), point];
      }
      return [...current.slice(-39), point];
    });
  }, [state?.telemetry, sensors]);

  useEffect(() => {
    if (
      !state ||
      state.transport !== "mock" ||
      paused ||
      ["CONNECTING", "E_STOP", "DEGRADED", "FAULT"].includes(state.safety_state)
    ) {
      return;
    }

    let active = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const telemetry = await api.simulationStep();
        if (active) {
          setState((current) =>
            current
              ? { ...current, safety_state: telemetry.state, telemetry }
              : current,
          );
          timer = window.setTimeout(tick, 100);
        }
      } catch (reason) {
        if (active) {
          setError(reason instanceof Error ? reason.message : "Simulation paused");
          setPaused(true);
        }
      }
    };
    timer = window.setTimeout(tick, 100);
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [paused, state?.transport, state?.safety_state]);

  const mergedEvents = useMemo(() => {
    const unique = new Map<number, SentinelEvent>();
    for (const event of [...eventsFromApi, ...liveEvents]) {
      unique.set(event.event_id, event);
    }
    return [...unique.values()]
      .sort((left, right) => left.event_id - right.event_id)
      .slice(-100);
  }, [eventsFromApi, liveEvents]);

  const commandCounts = metrics?.counters;
  const approved = commandCounts?.commands_approved ?? 0;
  const rejected = commandCounts?.commands_rejected ?? 0;
  const recentRejections = mergedEvents
    .filter((event) => event.category === "fault" || event.category === "command")
    .filter(
      (event) =>
        event.details.decision === "rejected" ||
        typeof event.details.reason === "string",
    )
    .slice(-5)
    .reverse();

  const rememberDecision = (
    decision: "approved" | "rejected",
    reason: string,
  ) => setLastDecision(`${decision.toUpperCase()} · ${reason}`);

  const runDecisionAction = async (
    action: () => Promise<{
      decision: { decision: "approved" | "rejected"; reason: string };
      agents?: AgentStatus[];
    }>,
    onApproved?: () => void,
  ) => {
    setBusy(true);
    setError("");
    try {
      const result = await action();
      rememberDecision(result.decision.decision, result.decision.reason);
      if (result.decision.decision === "approved") onApproved?.();
      const agents = result.agents;
      if (agents) {
        setState((current) => current && { ...current, agents });
      }
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Command request failed");
    } finally {
      setBusy(false);
    }
  };

  const startSimulation = () => {
    if (state?.safety_state === "E_STOP") return;
    void runDecisionAction(api.start, () => setPaused(false));
  };

  const pauseSimulation = () => {
    setPaused(true);
    void runDecisionAction(api.stop);
  };

  const resetSimulation = async () => {
    setPaused(true);
    setBusy(true);
    setError("");
    try {
      const result = await api.resetSimulation();
      setState((current) =>
        current
          ? {
              ...current,
              safety_state: result.telemetry.state,
              telemetry: result.telemetry,
            }
          : current,
      );
      setLastDecision("SIMULATION RESET · HOST MOCK");
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  };

  const activateEstop = async () => {
    setPaused(true);
    setBusy(true);
    setError("");
    try {
      const result = await api.emergencyStop();
      rememberDecision(result.decision.decision, result.decision.reason);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "E-stop request failed");
    } finally {
      setBusy(false);
    }
  };

  const recoverMockSafety = async () => {
    if (
      state?.transport !== "mock" ||
      !["DEGRADED", "FAULT"].includes(state.safety_state) ||
      !window.confirm(
        "Confirm host mock recovery? This cannot clear an emergency-stop latch.",
      )
    ) {
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.resetSafety("operator confirmed host mock recovery");
      setLastDecision("HOST MOCK SAFETY RECOVERY ACCEPTED");
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Recovery failed");
    } finally {
      setBusy(false);
    }
  };

  const runScenario = async () => {
    if (!selectedScenario) return;
    setPaused(true);
    setBusy(true);
    setError("");
    try {
      const result = await api.runScenario(selectedScenario);
      const decision = result.decision;
      if (
        decision &&
        typeof decision === "object" &&
        "decision" in decision &&
        "reason" in decision &&
        (decision.decision === "approved" || decision.decision === "rejected") &&
        typeof decision.reason === "string"
      ) {
        rememberDecision(decision.decision, decision.reason);
      } else {
        setLastDecision(
          `SCENARIO ${String(result.outcome ?? "COMPLETE").toUpperCase()}`,
        );
      }
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Scenario failed");
    } finally {
      setBusy(false);
    }
  };

  const setMotion = (linear: number, angular: number) => {
    void runDecisionAction(() => api.propose(linear, angular), () =>
      setPaused(false),
    );
  };

  const connectedLabel = connected
    ? "STREAM CONNECTED"
    : health
      ? "STREAM RECONNECTING"
      : "CONNECTING";
  const metadata = pageMeta[page];
  const isMock = state?.transport === "mock";
  const telemetryUnavailable =
    state?.transport === "qnx"
      ? "QNX target telemetry is not integrated. No host simulation data is substituted."
      : "Waiting for telemetry from the selected backend.";

  return (
    <div className="app-shell min-h-screen">
      <Sidebar
        activePage={page}
        onNavigate={setPage}
        transport={state?.transport}
      />
      <div className="app-main">
        <header className="topbar">
          <div className="topbar-title">
            <span className="mobile-brand">SENTINEL<span>X</span></span>
            <div className="breadcrumb">CONTROL SYSTEMS <span>/</span> {metadata.eyebrow}</div>
            <h1>{metadata.title}</h1>
          </div>
          <div className="topbar-status">
            <div className={`link-status ${connected ? "is-connected" : ""}`}>
              <span className="status-pulse" />
              <span>{connectedLabel}</span>
            </div>
            <div className={`transport-pill ${isMock ? "is-mock" : "is-qnx"}`}>
              {state ? (isMock ? "HOST MOCK · NOT QNX" : "QNX TARGET") : "MODE UNKNOWN"}
            </div>
            <div className="topbar-clock">
              <span>LOCAL TIME</span>
              <strong>{clock.toLocaleTimeString([], { hour12: false })}</strong>
            </div>
          </div>
        </header>

        <main className="workspace">
          <div className="workspace-heading">
            <div>
              <p className="eyebrow">UNIT SX-04 <span>•</span> {metadata.eyebrow}</p>
              <h2>{metadata.title}</h2>
            </div>
            <div className="workspace-meta">
              <span className={`state-chip state-${(state?.safety_state ?? "unknown").toLowerCase()}`}>
                <i />
                {state?.safety_state?.replace(/_/g, " ") ?? "AWAITING BACKEND"}
              </span>
              <span className="updated-at">
                {lastMessageAt
                  ? `LAST STREAM ${new Date(lastMessageAt).toLocaleTimeString()}`
                  : "NO TELEMETRY FRAME"}
              </span>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <ShieldAlert size={16} />
              <div><strong>Backend communication issue</strong><span>{error}</span></div>
              <button onClick={() => void refresh()}>RETRY</button>
            </div>
          )}

          {page === "dashboard" && (
            <div className="dashboard-page">
              <section className="summary-grid">
                <CounterCard
                  icon={<Bot size={17} />}
                  label="AGENT STATUS"
                  value={state?.agents.length ? `${state.agents.length} / 4` : "—"}
                  detail={state?.agents.length ? "REPORTING" : "NO AGENT CYCLE"}
                />
                <CounterCard
                  icon={<ShieldAlert size={17} />}
                  label="COMMANDS APPROVED"
                  value={String(approved)}
                  detail={`${rejected} REJECTED · API COUNTERS`}
                />
                <CounterCard
                  icon={<Gauge size={17} />}
                  label="SUPERVISOR LATENCY"
                  value={
                    metrics?.latency_ms.command_exchange
                      ? metrics.latency_ms.command_exchange.mean_ms.toFixed(1)
                      : "—"
                  }
                  detail="MEAN ROUND TRIP · MS"
                />
                <CounterCard
                  icon={<Activity size={17} />}
                  label="BACKEND UPTIME"
                  value={
                    metrics
                      ? `${(metrics.uptime_seconds / 60).toFixed(0)}m`
                      : "—"
                  }
                  detail={health?.status.toUpperCase() ?? "AWAITING HEALTH"}
                />
              </section>

              <div className="dashboard-grid">
                <div className="content-column">
                  {state?.telemetry ? (
                    <RobotMap
                      telemetry={state.telemetry}
                      environment={environment}
                      transport={state.transport}
                    />
                  ) : unavailable(telemetryUnavailable)}
                  {state?.telemetry ? (
                    <TelemetryCharts telemetry={state.telemetry} history={history} />
                  ) : null}
                  {isMock && (
                    <CommandControls
                      busy={busy}
                      paused={paused}
                      estop={state?.safety_state === "E_STOP"}
                      scenarios={scenarios}
                      selectedScenario={selectedScenario}
                      onScenarioChange={setSelectedScenario}
                      onStart={startSimulation}
                      onPause={pauseSimulation}
                      onReset={() => void resetSimulation()}
                      onRunScenario={() => void runScenario()}
                      onPropose={setMotion}
                    />
                  )}
                  {lastDecision && (
                    <div className="decision-strip" role="status">
                      <span>LAST SAFETY DECISION</span><strong>{lastDecision}</strong>
                    </div>
                  )}
                </div>

                <aside className="content-column">
                  <SafetyPanel
                    state={state?.safety_state ?? "CONNECTING"}
                    transport={state?.transport ?? "unknown"}
                    approved={approved}
                    rejected={rejected}
                    busy={busy}
                    onEmergencyStop={() => void activateEstop()}
                    onRecover={() => void recoverMockSafety()}
                    compact
                  />
                  <PerformancePanel metrics={metrics} />
                  <AgentPanel
                    agents={state?.agents ?? []}
                    busy={busy}
                    canRun={state?.transport === "mock"}
                    onRun={() => void runDecisionAction(api.agentTick, () => setPaused(false))}
                    compact
                  />
                  <EventLog events={mergedEvents} compact />
                </aside>
              </div>
            </div>
          )}

          {page === "agents" && (
            <div className="page-grid">
              <AgentPanel
                agents={state?.agents ?? []}
                busy={busy}
                canRun={state?.transport === "mock"}
                onRun={() => void runDecisionAction(api.agentTick, () => setPaused(false))}
              />
              <section className="panel authority-card">
                <div className="panel-heading">
                  <div><p className="eyebrow">TRUST BOUNDARY</p><h3>Proposal-only autonomy</h3></div>
                  <Bot size={18} />
                </div>
                <p>Agents inspect sensor data and produce movement proposals. They cannot authorize or directly execute motion.</p>
                <div className="authority-flow">
                  <span>AGENT PROPOSAL</span><b>→</b><span>SUPERVISOR VALIDATION</span><b>→</b><span>AUTHORIZED ACTUATION</span>
                </div>
                <small>{state?.transport === "qnx" ? "QNX SAFETY AUTHORITY · TARGET STATUS UNVERIFIED" : "HOST MOCK SUPERVISOR · DEVELOPMENT ONLY"}</small>
              </section>
            </div>
          )}

          {page === "safety" && (
            <div className="safety-page">
              <SafetyPanel
                state={state?.safety_state ?? "CONNECTING"}
                transport={state?.transport ?? "unknown"}
                approved={approved}
                rejected={rejected}
                busy={busy}
                onEmergencyStop={() => void activateEstop()}
                onRecover={() => void recoverMockSafety()}
              />
              <section className="panel rejection-panel">
                <div className="panel-heading">
                  <div><p className="eyebrow">VALIDATION AUDIT</p><h3>Recent rejections & faults</h3></div>
                  <span className="panel-counter">{rejected} TOTAL REJECTED</span>
                </div>
                {recentRejections.length ? (
                  <div className="reason-list">
                    {recentRejections.map((event) => (
                      <div className="reason-row" key={event.event_id}>
                        <span className="reason-mark"><ShieldAlert size={14} /></span>
                        <div><strong>{String(event.details.reason ?? event.message)}</strong><small>{new Date(event.timestamp_ms).toLocaleTimeString()} · {event.category.toUpperCase()}</small></div>
                        <code>{String(event.details.sequence ?? "—")}</code>
                      </div>
                    ))}
                  </div>
                ) : <div className="empty-state">No rejection or fault events recorded by the backend.</div>}
              </section>
            </div>
          )}

          {page === "telemetry" && (
            <div className="telemetry-page">
              {state?.telemetry ? (
                <>
                  <TelemetryPanel telemetry={state.telemetry} sensors={sensors} />
                  <TelemetryCharts telemetry={state.telemetry} history={history} />
                </>
              ) : unavailable(telemetryUnavailable)}
              <section className="panel resource-panel">
                <div className="panel-heading">
                  <div><p className="eyebrow">HOST RESOURCE MONITORING</p><h3>CPU & memory</h3></div>
                  <Cpu size={17} />
                </div>
                <div className="instrumentation-state">
                  <span className="instrumentation-dash">—</span>
                  <div><strong>Not instrumented</strong><small>CPU and memory metrics are not exposed by the current backend. No synthetic values are shown.</small></div>
                </div>
              </section>
            </div>
          )}

          {page === "events" && (
            <div className="events-page">
              <div className="event-page-header">
                <div><p className="eyebrow">APPROVALS · AGENTS · FAULTS</p><h3>Backend event history</h3></div>
                <span>{mergedEvents.length} / 100 BUFFERED</span>
              </div>
              <EventLog events={mergedEvents} />
            </div>
          )}

          <footer className="workspace-footer">
            <span><TerminalSquare size={13} /> SENTINELX CONTROL PLANE <b>v0.2</b></span>
            <span>AI PROPOSES <i /> INDEPENDENT SUPERVISOR VALIDATES</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
