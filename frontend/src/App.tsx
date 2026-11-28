import React, { useEffect, useMemo, useState } from "react";
import { Tabs } from "./components/Tabs";
import Dashboard from "./pages/Dashboard";
import Twin from "./pages/Twin";
import Blockchain from "./pages/Blockchain";
import AI from "./pages/AI";
import { connectSocket } from "./lib/socket";
import { nextDemoSample } from "./lib/demo";
import Compliance from "./pages/Compliance";
import Grid from "./pages/Grid";
import Supply from "./pages/Supply";
import Waste from "./pages/Waste";

type Telemetry = any;

export default function App() {
  const [active, setActive] = useState("Dashboard");
  const [history, setHistory] = useState<Telemetry[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [conn, setConn] = useState<"connecting" | "live" | "reconnecting">("connecting");
  const demo = import.meta.env.VITE_DEMO_MODE === "true";

  useEffect(() => {
    if (demo) {
      const id = setInterval(() => {
        const s = nextDemoSample();
        setHistory((h) => [...h.slice(-60), s]);
        if (s.anomaly_score > 3)
          setAlerts((a) => [
            ...a,
            { ts: s.ts, type: "anomaly", score: s.anomaly_score },
          ]);
      }, 1000);
      return () => clearInterval(id);
    } else {
      const sock = connectSocket();
      if (!sock) return;
      sock.on("connect", () => setConn("live"));
      sock.on("disconnect", () => setConn("reconnecting"));
      sock.io.on("reconnect_attempt", () => setConn("reconnecting"));
      sock.on("telemetry", (msg: any) => {
        setConn("live");
        setHistory((h) => [...h.slice(-120), msg]);
      });
      sock.on("alert", (a: any) => setAlerts((prev) => [...prev, a]));
      return () => sock.close();
    }
  }, [demo]);

  const tabs = useMemo(
    () => [
      "Dashboard",
      "Twin",
      "Blockchain",
      "AI",
      "Compliance",
      "Grid",
      "Supply",
      "Waste",
    ],
    []
  );
  return (
    <div className="max-w-6xl mx-auto p-4">
      <h1 className="text-2xl font-semibold mb-2">SMR Digital Twin Platform</h1>
      <p className="text-sm text-slate-600 mb-4">
        {demo
          ? "Demo Mode (UI-only, no backend)"
          : conn === "live"
          ? "● Live: connected to backend"
          : conn === "reconnecting"
          ? "○ Backend unavailable, reconnecting…"
          : "○ Connecting to backend…"}
      </p>
      <Tabs tabs={tabs} active={active} onChange={setActive} />
      {active === "Dashboard" && <Dashboard history={history} />}
      {active === "Twin" && <Twin history={history} />}
      {active === "Blockchain" && <Blockchain />}
      {active === "AI" && <AI history={history} alerts={alerts} />}
      {active === "Compliance" && <Compliance />}
      {active === "Grid" && <Grid />}
      {active === "Supply" && <Supply />}
      {active === "Waste" && <Waste />}
    </div>
  );
}
