const API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api";

const CONTROL_TOKEN = import.meta.env.VITE_SENTINELX_CONTROL_TOKEN ?? "";

function controlHeaders(): Record<string, string> {
  if (!CONTROL_TOKEN) return {};
  const nonce =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "")
      : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
  return {
    "X-SentinelX-Control-Token": CONTROL_TOKEN,
    "X-SentinelX-Timestamp-Ms": String(Date.now()),
    "X-SentinelX-Nonce": nonce,
  };
}

export interface Telemetry {
  x_m: number;
  y_m: number;
  heading_rad: number;
  linear_mps: number;
  angular_rps: number;
  obstacle_distance_m: number;
  battery_pct: number;
  state: string;
  timestamp_ms: number;
}

export interface AgentStatus {
  name: string;
  status: string;
  detail: string;
  latency_ms?: number;
}

export interface SentinelState {
  transport: "mock" | "qnx";
  safety_state: string;
  telemetry: Telemetry | null;
  agents: AgentStatus[];
}

export interface SentinelEvent {
  event_id: number;
  timestamp_ms: number;
  category: string;
  message: string;
  details: Record<string, unknown>;
}

export interface DecisionResponse {
  proposal?: {
    linear_mps: number;
    angular_rps: number;
    sequence: number;
  };
  decision: {
    decision: "approved" | "rejected";
    reason: string;
  };
  agents?: AgentStatus[];
  safety_state?: string;
}

export interface Scenario {
  scenario_id: number;
  scenario_key: string;
  name: string;
  description: string;
  seed: number;
}

export interface MetricsSnapshot {
  uptime_seconds: number;
  counters: Record<string, number>;
  latency_ms: Record<
    string,
    {
      count: number;
      mean_ms: number;
      min_ms: number;
      max_ms: number;
    }
  >;
  gateway?: {
    state: string;
    connected: boolean | null;
    gateway_connected?: boolean;
    safetyd_state?: string;
    safetyd_valid?: boolean;
    last_heartbeat_ms?: number | null;
    last_safetyd_state_ms?: number | null;
    reconnection_attempts?: number;
  };
}

export interface EnvironmentSnapshot {
  scenario: string;
  obstacles: Array<{ x_m: number; y_m: number; radius_m: number }>;
  destination: { x_m: number; y_m: number };
}

export interface SensorSnapshot {
  timestamp_ms: number;
  obstacle_distance_m: number;
  lidar_bearings_rad: number[];
  lidar_ranges_m: number[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...controlHeaders(),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string | { message?: string } }
      | null;
    const detail = body?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : (detail?.message ?? `Request failed (${response.status})`),
    );
  }
  return (await response.json()) as T;
}

export const api = {
  state: () => request<SentinelState>("/state"),
  health: () =>
    request<{
      status: string;
      transport: "mock" | "qnx";
      safety_state: string;
      qnx_connection: string;
    }>("/health"),
  agents: () => request<{ available: boolean; agents: AgentStatus[] }>("/agents"),
  safetyState: () =>
    request<{ state: string; authority: string; transport: string }>(
      "/safety/state",
    ),
  events: () => request<SentinelEvent[]>("/events?limit=100"),
  metrics: () => request<MetricsSnapshot>("/metrics"),
  scenarios: () =>
    request<{
      transport: "mock" | "qnx";
      simulation_available: boolean;
      scenarios: Scenario[];
    }>("/scenarios"),
  start: () => request<DecisionResponse>("/robot/start", { method: "POST" }),
  stop: () => request<DecisionResponse>("/robot/stop", { method: "POST" }),
  agentTick: () =>
    request<DecisionResponse>("/agents/tick", { method: "POST" }),
  propose: (linear_mps: number, angular_rps: number) =>
    request<DecisionResponse>("/proposals", {
      method: "POST",
      body: JSON.stringify({ linear_mps, angular_rps }),
    }),
  emergencyStop: () =>
    request<{
      safety_state: string;
      decision: { decision: "approved" | "rejected"; reason: string };
    }>("/safety/emergency-stop", { method: "POST" }),
  resetSimulation: () =>
    request<{
      reset: boolean;
      transport: "mock";
      mode_label: string;
      telemetry: Telemetry;
    }>("/simulation/reset", { method: "POST" }),
  resetSafety: (reason?: string) =>
    request<Record<string, unknown>>("/safety/reset", {
      method: "POST",
      body: JSON.stringify({ confirm: true, reason }),
    }),
  runScenario: (scenarioId: number | string) =>
    request<Record<string, unknown>>(
      `/scenarios/${encodeURIComponent(scenarioId)}/run`,
      { method: "POST" },
    ),
  simulationStep: () =>
    request<Telemetry>("/simulation/step", { method: "POST" }),
};

export const websocketUrl = `${API_BASE.replace(/^http/, "ws").replace(
  /\/api\/?$/,
  "/ws/telemetry",
)}${CONTROL_TOKEN ? `?control_token=${encodeURIComponent(CONTROL_TOKEN)}` : ""}`;
