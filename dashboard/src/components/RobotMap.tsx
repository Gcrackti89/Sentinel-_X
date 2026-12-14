import { Crosshair, LocateFixed, MapPin } from "lucide-react";
import {
  EnvironmentSnapshot,
  Telemetry,
} from "../services/api";

interface Props {
  telemetry: Telemetry;
  environment: EnvironmentSnapshot | null;
  transport: string;
}

const viewWidth = 900;
const viewHeight = 340;
const plotLeft = 56;
const plotTop = 24;
const plotWidth = 800;
const plotHeight = 274;
const minX = -1;
const maxX = 12;
const minY = -4;
const maxY = 4;

function project(x: number, y: number) {
  return {
    x: plotLeft + ((x - minX) / (maxX - minX)) * plotWidth,
    y: plotTop + ((maxY - y) / (maxY - minY)) * plotHeight,
  };
}

export default function RobotMap({
  telemetry,
  environment,
  transport,
}: Props) {
  const robot = project(telemetry.x_m, telemetry.y_m);
  const destination = environment
    ? project(environment.destination.x_m, environment.destination.y_m)
    : null;

  return (
    <section className="panel map-panel">
      <div className="panel-heading map-heading">
        <div>
          <p className="eyebrow">{transport === "mock" ? "HOST SIMULATION / XY PLANE" : "QNX TARGET / POSITION"}</p>
          <h3>Robot environment</h3>
        </div>
        <div className="map-live-tag"><i /> {environment ? environment.scenario.replace(/-/g, " ") : "MAP DATA PENDING"}</div>
      </div>
      <div className="map-stage">
        <svg
          className="robot-map"
          viewBox={`0 0 ${viewWidth} ${viewHeight}`}
          role="img"
          aria-label="Robot, destination, and obstacles received from the backend environment"
        >
          <defs>
            <pattern id="map-grid" width="38" height="38" patternUnits="userSpaceOnUse">
              <path d="M 38 0 L 0 0 0 38" className="grid-line" fill="none" />
            </pattern>
            <radialGradient id="map-glow">
              <stop offset="0%" stopColor="#5bd9b3" stopOpacity=".09" />
              <stop offset="100%" stopColor="#5bd9b3" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect x="12" y="12" width="876" height="314" rx="9" className="map-background" />
          <rect x="22" y="19" width="856" height="286" fill="url(#map-grid)" />
          <ellipse cx="430" cy="164" rx="330" ry="130" fill="url(#map-glow)" />
          {Array.from({ length: 14 }, (_, index) => {
            const x = project(index - 1, 0).x;
            return <line key={`x-${index}`} x1={x} y1={plotTop} x2={x} y2={plotTop + plotHeight} className="map-axis" />;
          })}
          {Array.from({ length: 9 }, (_, index) => {
            const y = project(0, index - 4).y;
            return <line key={`y-${index}`} x1={plotLeft} y1={y} x2={plotLeft + plotWidth} y2={y} className="map-axis map-axis-horizontal" />;
          })}
          <line x1={plotLeft} y1={plotTop + plotHeight / 2} x2={plotLeft + plotWidth} y2={plotTop + plotHeight / 2} className="map-zero-axis" />

          {destination && (
            <>
              <line x1={robot.x} y1={robot.y} x2={destination.x} y2={destination.y} className="goal-vector" />
              <g transform={`translate(${destination.x} ${destination.y})`}>
                <circle r="13" className="destination-halo" />
                <path d="M -5 -6 L 5 -6 L 5 1 L 0 7 L -5 1 Z" className="destination-icon" />
              </g>
            </>
          )}

          {(environment?.obstacles ?? []).map((obstacle, index) => {
            const point = project(obstacle.x_m, obstacle.y_m);
            const radius = Math.max(5, obstacle.radius_m * (plotWidth / (maxX - minX)));
            return (
              <g key={`${obstacle.x_m}-${obstacle.y_m}-${index}`}>
                <circle cx={point.x} cy={point.y} r={radius + 12} className="obstacle-range" />
                <circle cx={point.x} cy={point.y} r={radius} className="obstacle-core" />
                <circle cx={point.x} cy={point.y} r="2" className="obstacle-center" />
              </g>
            );
          })}

          <g transform={`translate(${robot.x} ${robot.y}) rotate(${(telemetry.heading_rad * 180) / Math.PI})`}>
            <circle r="25" className="robot-range" />
            <circle r="15" className="robot-body" />
            <path d="M 11 0 L -5 -6 L -3 0 L -5 6 Z" className="robot-direction" />
          </g>
          <text x="54" y="320" className="map-axis-label">−1 m</text>
          <text x="815" y="320" className="map-axis-label">12 m</text>
          <text x="24" y="31" className="map-axis-label">+4 m</text>
          <text x="24" y="299" className="map-axis-label">−4 m</text>
        </svg>

        <div className="map-overlay map-overlay-top"><Crosshair size={13} /> LIVE POSITION FIX</div>
        <div className="map-overlay map-overlay-bottom">
          <span><LocateFixed size={13} /> X {telemetry.x_m.toFixed(2)} · Y {telemetry.y_m.toFixed(2)} m</span>
          {destination && <span><MapPin size={13} /> GOAL {environment?.destination.x_m.toFixed(1)}, {environment?.destination.y_m.toFixed(1)}</span>}
        </div>
      </div>
      <div className="map-legend">
        <span><i className="legend-robot" /> Robot</span>
        <span><i className="legend-obstacle" /> Environment obstacle</span>
        <span><i className="legend-goal" /> Destination vector</span>
        <span className="map-heading-value">HEADING {(telemetry.heading_rad * 180 / Math.PI).toFixed(0)}°</span>
      </div>
    </section>
  );
}
