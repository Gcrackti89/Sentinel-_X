import { Clock3, Gauge, TrendingUp } from "lucide-react";
import { MetricsSnapshot } from "../services/api";

interface Props {
  metrics: MetricsSnapshot | null;
}

export default function PerformancePanel({ metrics }: Props) {
  const counters = metrics?.counters;
  const total = counters?.commands_total ?? 0;
  const approved = counters?.commands_approved ?? 0;
  const rejected = counters?.commands_rejected ?? 0;
  const approvalRate = total ? (approved / total) * 100 : 0;
  const latency = metrics?.latency_ms.command_exchange;

  return (
    <section className="panel performance-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">BACKEND-REPORTED METRICS</p>
          <h3>Performance</h3>
        </div>
        <span className="metrics-source"><i /> {metrics ? "LIVE API" : "WAITING"}</span>
      </div>
      {metrics ? (
        <>
          <div className="performance-kpis">
            <div><TrendingUp size={14} /><strong>{total.toLocaleString()}</strong><span>PROPOSALS</span></div>
            <div><Clock3 size={14} /><strong>{latency ? latency.mean_ms.toFixed(1) : "—"}<small>{latency ? " ms" : ""}</small></strong><span>MEAN ROUND TRIP</span></div>
            <div><Gauge size={14} /><strong>{approvalRate.toFixed(0)}<small>%</small></strong><span>APPROVAL RATE</span></div>
          </div>
          <div className="approval-meter" aria-label={`${approvalRate.toFixed(0)} percent of proposals approved`}>
            <span style={{ width: `${approvalRate}%` }} />
          </div>
          <div className="performance-legend">
            <span><i className="approved-dot" /> {approved} approved</span>
            <span><i className="rejected-dot" /> {rejected} rejected</span>
          </div>
        </>
      ) : (
        <div className="empty-state">Performance counters have not been received.</div>
      )}
      <div className="performance-foot">
        <span>UPTIME {metrics ? `${(metrics.uptime_seconds / 60).toFixed(1)} MIN` : "—"}</span>
        <span>SIM STEPS {counters?.simulation_steps?.toLocaleString() ?? "—"}</span>
      </div>
    </section>
  );
}
