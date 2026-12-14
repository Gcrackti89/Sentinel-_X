import {
  Activity,
  Bot,
  LayoutDashboard,
  ListChecks,
  ShieldCheck,
} from "lucide-react";

export type DashboardPage =
  | "dashboard"
  | "agents"
  | "safety"
  | "telemetry"
  | "events";

interface Props {
  activePage: DashboardPage;
  onNavigate: (page: DashboardPage) => void;
  transport?: string;
}

const navigation = [
  { id: "dashboard", label: "Dashboard", Icon: LayoutDashboard },
  { id: "agents", label: "Agents", Icon: Bot },
  { id: "safety", label: "Safety center", Icon: ShieldCheck },
  { id: "telemetry", label: "Telemetry", Icon: Activity },
  { id: "events", label: "Events", Icon: ListChecks },
] as const;

export default function Sidebar({ activePage, onNavigate, transport }: Props) {
  const authority =
    transport === "mock"
      ? "HOST MOCK · NOT QNX"
      : transport === "qnx"
        ? "QNX TARGET · UNVERIFIED"
        : "AWAITING BACKEND";
  return (
    <aside className="sidebar">
      <a className="brand-lockup" href="#" aria-label="SentinelX control center">
        <span className="brand-symbol"><i /><i /><i /></span>
        <span className="brand-name">SENTINEL<span>X</span><small>ROBOTICS CONTROL</small></span>
      </a>

      <div className="sidebar-section-label">WORKSPACE</div>
      <nav className="sidebar-nav" aria-label="Primary navigation">
        {navigation.map(({ id, label, Icon }) => (
          <button
            aria-current={activePage === id ? "page" : undefined}
            className={`nav-item ${activePage === id ? "active" : ""}`}
            key={id}
            onClick={() => onNavigate(id)}
          >
            <Icon size={17} strokeWidth={1.8} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-target-icon"><ShieldCheck size={17} /></div>
        <div>
          <strong>SAFETY AUTHORITY</strong>
          <span>{authority}</span>
        </div>
        <span className="target-dot" />
        <p>Agents propose only. Motion requires the configured supervisor.</p>
        <div className="sidebar-version"><span>BUILD</span><code>DEV / 0.2.0</code></div>
      </div>
    </aside>
  );
}
