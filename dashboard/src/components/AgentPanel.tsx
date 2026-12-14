import { Eye, LifeBuoy, Route, ShieldAlert, Zap } from "lucide-react";
import { AgentStatus } from "../services/api";

const roster = [
  { name: "perception", label: "Perception", role: "Sensor fusion", Icon: Eye },
  { name: "navigation", label: "Navigation", role: "Path planning", Icon: Route },
  { name: "risk", label: "Risk prediction", role: "Hazard assessment", Icon: ShieldAlert },
  { name: "recovery", label: "Recovery", role: "Fault response", Icon: LifeBuoy },
];

interface Props {
  agents: AgentStatus[];
  busy: boolean;
  canRun: boolean;
  onRun: () => void;
  compact?: boolean;
}

export default function AgentPanel({
  agents,
  busy,
  canRun,
  onRun,
  compact,
}: Props) {
  const byName = new Map(agents.map((agent) => [agent.name, agent]));
  const reporting = agents.filter((agent) => agent.status !== "failed").length;

  return (
    <section className={`panel agent-panel ${compact ? "panel-compact" : ""}`}>
      <div className="panel-heading">
        <div>
          <p className="eyebrow">PROPOSAL PIPELINE</p>
          <h3>Autonomy agents</h3>
        </div>
        <button
          className="icon-action agent-run-button"
          onClick={onRun}
          disabled={busy || !canRun}
          title={canRun ? "Run one agent proposal cycle" : "Agent simulation requires host telemetry"}
          aria-label="Run one agent proposal cycle"
        >
          <Zap size={15} />
        </button>
      </div>
      <div className="agent-roster">
        {roster.map(({ name, label, role, Icon }) => {
          const agent = byName.get(name);
          const status = agent?.status ?? "not run";
          return (
            <article className="agent-card" key={name}>
              <span className={`agent-icon agent-icon-${name}`}><Icon size={16} /></span>
              <div className="agent-card-copy">
                <strong>{label}</strong>
                <span>{agent?.detail ?? role}</span>
              </div>
              <div className={`agent-status status-${status.replace(/\s+/g, "-")}`}>
                <i />
                <span>{status}</span>
                {typeof agent?.latency_ms === "number" && (
                  <small>{agent.latency_ms.toFixed(0)} ms</small>
                )}
              </div>
            </article>
          );
        })}
      </div>
      <div className="agent-panel-footer">
        <span><i /> {agents.length ? `${reporting} / 4 AGENTS REPORTED` : canRun ? "AWAITING FIRST AGENT CYCLE" : "TARGET TELEMETRY UNAVAILABLE"}</span>
        <span>PROPOSALS ONLY</span>
      </div>
    </section>
  );
}
