import { useEffect, useState } from "react";
import {
  EnvironmentSnapshot,
  SentinelEvent,
  SentinelState,
  SensorSnapshot,
  websocketUrl,
} from "../services/api";

interface SnapshotMessage {
  type: "snapshot";
  state: SentinelState;
  events: SentinelEvent[];
  environment: EnvironmentSnapshot | null;
}

interface TelemetryMessage {
  type: "telemetry";
  state: SentinelState;
  sensors: SensorSnapshot | null;
  environment: EnvironmentSnapshot | null;
}

type SocketMessage =
  | SnapshotMessage
  | TelemetryMessage
  | { type: "event"; event: SentinelEvent }
  | { type: "heartbeat" | "resync_required" };

export function useWebSocket() {
  const [connected, setConnected] = useState(false);
  const [snapshot, setSnapshot] = useState<SentinelState | null>(null);
  const [events, setEvents] = useState<SentinelEvent[]>([]);
  const [sensors, setSensors] = useState<SensorSnapshot | null>(null);
  const [environment, setEnvironment] =
    useState<EnvironmentSnapshot | null>(null);
  const [lastMessageAt, setLastMessageAt] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    let startupTimer: number | undefined;
    let retryTimer: number | undefined;
    let socket: WebSocket | undefined;

    const connect = () => {
      socket = new WebSocket(websocketUrl);
      socket.onopen = () => {
        if (active) setConnected(true);
      };
      socket.onmessage = (message) => {
        if (!active) return;
        try {
          const data = JSON.parse(message.data) as SocketMessage;
          setLastMessageAt(Date.now());
          if (data.type === "snapshot") {
            setSnapshot(data.state);
            setEvents(data.events);
            setEnvironment(data.environment);
          } else if (data.type === "event") {
            setEvents((current) => [...current, data.event].slice(-100));
          } else if (data.type === "telemetry") {
            setSnapshot(data.state);
            setSensors(data.sensors);
            setEnvironment(data.environment);
          }
        } catch {
          socket?.close();
        }
      };
      socket.onclose = (event) => {
        if (!active) return;
        setConnected(false);
        if (event.code === 4401) return;
        retryTimer = window.setTimeout(connect, 1500);
      };
      socket.onerror = () => socket?.close();
    };

    startupTimer = window.setTimeout(connect, 0);
    return () => {
      active = false;
      window.clearTimeout(startupTimer);
      window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, []);

  return { connected, snapshot, events, sensors, environment, lastMessageAt };
}
