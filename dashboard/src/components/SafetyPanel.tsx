import { AlertOctagon, CheckCircle2, ShieldCheck } from "lucide-react";

interface Props {
  state: string;
  transport: string;
  approved: number;
  rejected: number;
  busy: boolean;
  onEmergencyStop: () => void;
  onRecover: () => void;
  compact?: boolean;
}

export default function SafetyPanel({
  state,
  transport,
  approved,
  rejected,
  busy,
  onEmergencyStop,
  onRecover,
  compact,
}: Props) {
  const emergency = state === "E_STOP";
  const degraded = ["DEGRADED", "FAULT", "UNKNOWN", "CONNECTING"].includes(state);
  const canRecover = transport === "mock" && ["DEGRADED", "FAULT"].includes(state);
  const qnx = transport === "qnx";
  const stateClass = emergency ? "safety-estop" : degraded ? "safety-degraded" : "safety-ready";

  return (
    <section className={`panel safety-panel ${stateClass} ${compact ? "panel-compact" : ""}`}>
      <div className="panel-heading">
        <div>
          <p className="eyebrow">INDEPENDENT AUTHORITY</p>
          <h3>Safety supervisor</h3>
        </div>
        <ShieldCheck className="safety-shield" size={19} />
      </div>
      <div className="safety-authority">
        <span className="authority-icon">
          {emergency ? <AlertOctagon size={20} /> : <ShieldCheck size={20} />}
        </span>
        <div>
          <span className="authority-label">CURRENT STATE</span>
          <strong>{state.replace(/_/g, " ")}</strong>
          <small>{qnx ? "QNX TARGET · STATE FROM API" : "HOST MOCK · NOT QNX"}</small>
        </div>
        <span className="authority-led"><i /></span>
      </div>
      <div className="safety-command-stats">
        <div><span>APPROVED</span><strong>{approved.toLocaleString()}</strong></div>
        <div><span>REJECTED</span><strong>{rejected.toLocaleString()}</strong></div>
        <div><span>AUTHORITY</span><strong>{qnx ? "QNX" : "MOCK"}</strong></div>
      </div>
      <button
        className="estop-button"
        onClick={onEmergencyStop}
        disabled={busy || emergency}
      >
        <AlertOctagon size={15} />
        {emergency ? "EMERGENCY STOP LATCHED" : "ACTIVATE EMERGENCY STOP"}
      </button>
      {canRecover && (
        <button
          className="action-button safety-recovery-button"
          onClick={onRecover}
          disabled={busy}
        >
          Confirm host mock recovery
        </button>
      )}
      <p className="safety-note">
        {emergency
          ? "Motion remains inhibited. E-stop is latched and cannot be cleared from this dashboard."
          : canRecover
            ? "Recovery requires explicit operator confirmation and fresh sensor data. This control cannot clear an E-stop."
          : qnx
            ? "E-stop uses the priority gateway path. Delivery errors are shown as unconfirmed."
            : "Development supervisor only; this control is not a physical robot E-stop."}
      </p>
      {!compact && (
        <div className="safety-integrity">
          <CheckCircle2 size={14} />
          <span>AI agents have no movement authorization authority.</span>
        </div>
      )}
    </section>
  );
}
