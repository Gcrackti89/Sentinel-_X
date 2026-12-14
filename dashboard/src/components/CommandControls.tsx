import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";
import { Scenario } from "../services/api";

interface Props {
  busy: boolean;
  paused: boolean;
  estop: boolean;
  scenarios: Scenario[];
  selectedScenario: string;
  onScenarioChange: (value: string) => void;
  onStart: () => void;
  onPause: () => void;
  onReset: () => void;
  onRunScenario: () => void;
  onPropose: (linear: number, angular: number) => void;
}

export default function CommandControls({
  busy,
  paused,
  estop,
  scenarios,
  selectedScenario,
  onScenarioChange,
  onStart,
  onPause,
  onReset,
  onRunScenario,
  onPropose,
}: Props) {
  const disabled = busy || estop;

  return (
    <section className="panel controls-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">OPERATOR CONTROLS</p>
          <h3>Simulation & motion proposals</h3>
        </div>
        <span className="proposal-only-tag"><ShieldAlert size={13} /> SUPERVISOR-VALIDATED</span>
      </div>

      <div className="simulation-actions">
        <button className="action-button action-primary" onClick={onStart} disabled={disabled || !paused}>
          <Play size={15} fill="currentColor" /> Start simulation
        </button>
        <button className="action-button" onClick={onPause} disabled={disabled || paused}>
          <Pause size={15} /> Pause
        </button>
        <button className="action-button" onClick={onReset} disabled={busy}>
          <RotateCcw size={15} /> Reset simulation
        </button>
      </div>

      <div className="controls-divider" />

      <div className="control-lower">
        <div className="manual-control">
          <div className="control-label"><span>MANUAL PROPOSAL</span><small>m/s · rad/s</small></div>
          <div className="direction-pad">
            <button aria-label="Propose forward motion" disabled={disabled} onClick={() => onPropose(0.25, 0)}>
              <ArrowUp size={17} /><span>FWD</span>
            </button>
            <button aria-label="Propose reverse motion" disabled={disabled} onClick={() => onPropose(-0.15, 0)}>
              <ArrowDown size={17} /><span>REV</span>
            </button>
            <button aria-label="Propose left turn" disabled={disabled} onClick={() => onPropose(0, 0.35)}>
              <ArrowLeft size={17} /><span>LEFT</span>
            </button>
            <button aria-label="Propose right turn" disabled={disabled} onClick={() => onPropose(0, -0.35)}>
              <ArrowRight size={17} /><span>RIGHT</span>
            </button>
          </div>
        </div>

        <div className="scenario-control">
          <div className="control-label"><span>FAULT INJECTION SCENARIO</span><small>HOST MOCK ONLY</small></div>
          <div className="scenario-actions">
            <select
              aria-label="Select fault scenario"
              disabled={busy || scenarios.length === 0}
              value={selectedScenario}
              onChange={(event) => onScenarioChange(event.target.value)}
            >
              {scenarios.map((scenario) => (
                <option key={scenario.scenario_id} value={scenario.scenario_id}>
                  {String(scenario.scenario_id).padStart(2, "0")} · {scenario.name}
                </option>
              ))}
            </select>
            <button className="action-button action-scenario" onClick={onRunScenario} disabled={busy || !selectedScenario}>
              <TriangleAlert size={14} /> Run
            </button>
          </div>
          <p>Fault scenarios alter the host simulation only; they do not represent QNX target execution.</p>
        </div>
      </div>
      <div className="controls-footnote">
        <span><i /> Every movement is a proposal; only the configured supervisor can authorize it.</span>
        {estop && <strong>ESTOP LATCHED · CONTROLS INHIBITED</strong>}
      </div>
    </section>
  );
}
