import { Activity, Battery, Radar, RotateCw } from "lucide-react";
import type { ReactNode } from "react";
import { SensorSnapshot, Telemetry } from "../services/api";

interface Props {
  telemetry: Telemetry;
  sensors: SensorSnapshot | null;
}

function Metric({
  icon,
  label,
  value,
  unit,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  unit: string;
}) {
  return (
    <div className="telemetry-metric">
      <span className="telemetry-metric-icon">{icon}</span>
      <div>
        <small>{label}</small>
        <strong>{value}<em>{unit}</em></strong>
      </div>
    </div>
  );
}

export default function TelemetryPanel({ telemetry, sensors }: Props) {
  const timestamp = sensors?.timestamp_ms ?? telemetry.timestamp_ms;
  const ageMs = Math.max(0, Date.now() - timestamp);
  const freshness = ageMs > 1000 ? "STALE" : "FRESH";

  return (
    <section className="panel telemetry-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">LIVE SENSOR VALUES</p>
          <h3>Robot telemetry</h3>
        </div>
        <span className={`sensor-freshness ${freshness === "FRESH" ? "fresh" : "stale"}`}>
          <i /> {freshness}
        </span>
      </div>
      <div className="telemetry-metrics-grid">
        <Metric icon={<Activity size={15} />} label="LINEAR VELOCITY" value={telemetry.linear_mps.toFixed(2)} unit="m/s" />
        <Metric icon={<RotateCw size={15} />} label="ANGULAR VELOCITY" value={telemetry.angular_rps.toFixed(2)} unit="rad/s" />
        <Metric icon={<Radar size={15} />} label="OBSTACLE CLEARANCE" value={telemetry.obstacle_distance_m.toFixed(2)} unit="m" />
        <Metric icon={<Battery size={15} />} label="BATTERY" value={telemetry.battery_pct.toFixed(0)} unit="%" />
      </div>
      <div className="telemetry-footer">
        <span>LAST SENSOR FRAME</span>
        <strong>{new Date(timestamp).toLocaleTimeString([], { hour12: false })}</strong>
        <b>{sensors ? `${sensors.lidar_ranges_m.length} LIDAR RAYS` : "LIDAR DATA NOT RECEIVED"}</b>
      </div>
    </section>
  );
}
