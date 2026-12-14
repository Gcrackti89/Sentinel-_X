import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Telemetry } from "../services/api";

export interface TelemetryPoint {
  timestamp_ms: number;
  linear_mps: number;
  angular_rps: number;
  obstacle_distance_m: number;
}

interface Props {
  telemetry: Telemetry;
  history: TelemetryPoint[];
}

function ChartTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ name: string; value: number; color: string }>;
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <span>{label}</span>
      {payload.map((item) => (
        <strong key={item.name} style={{ color: item.color }}>
          {item.name} <b>{item.value.toFixed(2)}</b>
        </strong>
      ))}
    </div>
  );
}

export default function TelemetryCharts({ telemetry, history }: Props) {
  const data = history.map((point) => ({
    ...point,
    time: new Date(point.timestamp_ms).toLocaleTimeString([], {
      minute: "2-digit",
      second: "2-digit",
    }),
  }));
  const latest = data[data.length - 1];

  return (
    <section className="panel charts-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">LIVE SENSOR STREAM</p>
          <h3>Motion & clearance</h3>
        </div>
        <span className="chart-source"><i /> {history.length ? "WEBSOCKET DATA" : "WAITING FOR SAMPLES"}</span>
      </div>
      <div className="chart-grid">
        <div className="chart-block">
          <div className="chart-title"><span>VELOCITY</span><small>m/s · rad/s</small></div>
          {data.length ? (
            <ResponsiveContainer width="100%" height={150}>
              <LineChart data={data} margin={{ top: 8, right: 7, bottom: 0, left: -20 }}>
                <CartesianGrid stroke="#202a36" strokeDasharray="3 5" vertical={false} />
                <XAxis dataKey="time" tick={{ fill: "#718093", fontSize: 9 }} axisLine={false} tickLine={false} minTickGap={20} />
                <YAxis tick={{ fill: "#718093", fontSize: 9 }} axisLine={false} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <Line name="Linear" dataKey="linear_mps" stroke="#81e6c1" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Line name="Angular" dataKey="angular_rps" stroke="#83a9ff" strokeWidth={1.7} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : <div className="chart-empty">No live samples received yet.</div>}
        </div>
        <div className="chart-block">
          <div className="chart-title">
            <span>OBSTACLE CLEARANCE</span>
            <small>{latest ? `${latest.obstacle_distance_m.toFixed(2)} m NOW` : "m"}</small>
          </div>
          {data.length ? (
            <ResponsiveContainer width="100%" height={150}>
              <LineChart data={data} margin={{ top: 8, right: 7, bottom: 0, left: -20 }}>
                <CartesianGrid stroke="#202a36" strokeDasharray="3 5" vertical={false} />
                <XAxis dataKey="time" tick={{ fill: "#718093", fontSize: 9 }} axisLine={false} tickLine={false} minTickGap={20} />
                <YAxis tick={{ fill: "#718093", fontSize: 9 }} axisLine={false} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <Line name="Clearance" dataKey="obstacle_distance_m" stroke="#ffb56b" strokeWidth={2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : <div className="chart-empty">No live samples received yet.</div>}
        </div>
      </div>
      <div className="chart-footnote">
        <span><i className="legend-linear" /> Linear velocity</span>
        <span><i className="legend-angular" /> Angular velocity</span>
        <span><i className="legend-clearance" /> Sensor clearance</span>
        <span className="chart-updated">SAMPLE {new Date(telemetry.timestamp_ms).toLocaleTimeString()}</span>
      </div>
    </section>
  );
}
