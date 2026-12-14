import { AlertTriangle, ArrowUpRight, ScrollText } from "lucide-react";
import { SentinelEvent } from "../services/api";

interface Props {
  events: SentinelEvent[];
  compact?: boolean;
}

function detailString(value: unknown): string | null {
  return typeof value === "string" || typeof value === "number"
    ? String(value)
    : null;
}

export default function EventLog({ events, compact }: Props) {
  const recent = [...events].reverse().slice(0, compact ? 6 : 100);

  return (
    <section className={`panel event-panel ${compact ? "panel-compact" : ""}`}>
      <div className="panel-heading">
        <div>
          <p className="eyebrow">IMMUTABLE-STYLE AUDIT VIEW</p>
          <h3>System events</h3>
        </div>
        <span className="panel-counter"><ScrollText size={13} /> {events.length} RECORDS</span>
      </div>
      {recent.length ? (
        <div className="event-table-wrap">
          <table className="event-table">
            <thead>
              <tr><th>TIME</th><th>SEVERITY / SOURCE</th><th>EVENT</th><th>DECISION</th></tr>
            </thead>
            <tbody>
              {recent.map((event) => {
                const decision = detailString(event.details.decision);
                const reason = detailString(event.details.reason);
                const agent = detailString(event.details.agent_id) ?? detailString(event.details.source);
                const severity =
                  event.category === "fault" || decision === "rejected"
                    ? "high"
                    : event.category === "safety"
                      ? "safety"
                      : "info";
                return (
                  <tr key={event.event_id}>
                    <td className="event-time">
                      <strong>{new Date(event.timestamp_ms).toLocaleTimeString([], { hour12: false })}</strong>
                      <small>#{String(event.event_id).padStart(4, "0")}</small>
                    </td>
                    <td>
                      <span className={`severity-chip severity-${severity}`}>
                        {severity === "high" && <AlertTriangle size={11} />}
                        {event.category.toUpperCase()}
                      </span>
                      <small className="event-source">{agent ?? "system"}</small>
                    </td>
                    <td className="event-message">
                      <strong>{event.message}</strong>
                      {reason && <small>Reason: {reason}</small>}
                    </td>
                    <td className="event-decision">
                      {decision ? (
                        <span className={`decision-tag decision-${decision}`}>{decision.toUpperCase()}</span>
                      ) : (
                        <span className="decision-none"><ArrowUpRight size={12} /> logged</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty-state">
          {compact ? "Waiting for backend events." : "No event records returned by the backend."}
        </div>
      )}
      {!compact && (
        <div className="event-table-footer">
          <span>ORDERED BY BACKEND EVENT ID</span>
          <span>RETENTION WINDOW · LAST 100</span>
        </div>
      )}
    </section>
  );
}
